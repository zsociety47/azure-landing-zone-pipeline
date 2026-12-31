#!/usr/bin/env python3
"""Overwrite and delete files on disk-data, restore, and compare fingerprints.

Run from the Mac with Azure CLI signed in. Uses Run Command. No inbound
access and no new roles. Prints each step. Fails closed. --dry-run reads
Azure and changes nothing.

Always ends by detaching disk-restored and reattaching disk-data, also
after a failure, so teardown and Terraform still work. Only one restored
disk may exist, named disk-restored.

Does not print subscription ids, principal ids, or keys.
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import time

SUFFIX = "zeon01"
GROUP = f"rg-disk-{SUFFIX}"
VM = "vm-disk"
DISK = "disk-data"
RESTORED = "disk-restored"
VAULT = "bvault-disk"
INSTANCE = "backup-disk-data"
POLICY = "policy-disk-hourly"
RULE = "BackupIntervals"
MOUNT = "/mnt/disk-data"
FINGERPRINTS = pathlib.Path(__file__).resolve().parent.parent / "docs" / "proofs" / "disk-restore-fingerprints.json"
READ_TIMEOUT = 60
RUN_TIMEOUT = 300
BACKUP_TIMEOUT = 1800
RESTORE_TIMEOUT = 1800

KEEP = "keep.txt"
OVERWRITE = "overwrite.txt"
DELETE = "delete.txt"
KEEP_BODY = "disk-keep-v1"
OVERWRITE_BODY = "disk-overwrite-v1"
DELETE_BODY = "disk-delete-v1"
OVERWRITE_AFTER = "disk-overwrite-v2"


def az(*args, timeout=READ_TIMEOUT):
    try:
        run = subprocess.run(
            ["az", *args, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None
    if run.returncode != 0 or not run.stdout.strip():
        return None
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        return None


def az_ok(*args, timeout=READ_TIMEOUT):
    try:
        run = subprocess.run(
            ["az", *args, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, None
    if run.returncode != 0:
        return False, None
    if not run.stdout.strip():
        return True, {}
    try:
        return True, json.loads(run.stdout)
    except json.JSONDecodeError:
        return False, None


def step(number, label):
    print(f"{number:02d}  {label}")


def fail(label):
    print(f"FAIL  {label}")
    return 1


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def expected_fingerprints():
    return {
        KEEP: sha256_text(KEEP_BODY),
        OVERWRITE: sha256_text(OVERWRITE_BODY),
        DELETE: sha256_text(DELETE_BODY),
    }


def run_command(script):
    result = az(
        "vm", "run-command", "invoke",
        "-g", GROUP, "-n", VM,
        "--command-id", "RunShellScript",
        "--scripts", script,
        timeout=RUN_TIMEOUT,
    )
    if not isinstance(result, dict):
        return None
    text = "\n".join(item.get("message") or "" for item in result.get("value") or [])
    if "[stdout]" in text:
        text = text.split("[stdout]", 1)[1].split("[stderr]", 1)[0]
    return text


def parse_hashes(text):
    found = {}
    for line in (text or "").splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and len(parts[0]) == 64:
            found[pathlib.Path(parts[1]).name] = parts[0]
    return found


def attached_disks(machine):
    disks = ((machine or {}).get("storageProfile") or {}).get("dataDisks") or []
    return sorted(item.get("name") for item in disks if item.get("name"))


def protection_state(instance):
    props = (instance or {}).get("properties") or instance or {}
    return (
        props.get("currentProtectionState")
        or props.get("protectionState")
        or (instance or {}).get("protectionState")
    )


def job_status(job):
    props = (job or {}).get("properties") or job or {}
    return props.get("status") or (job or {}).get("status")


def wait_for_jobs(before_ids, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        jobs = az("dataprotection", "job", "list", "-g", GROUP, "-v", VAULT) or []
        new_jobs = [job for job in jobs if (job.get("name") or job.get("id")) not in before_ids]
        if new_jobs:
            statuses = [job_status(job) for job in new_jobs]
            if any(status in ("Failed", "Cancelled") for status in statuses):
                return False, statuses
            if statuses and all(status in ("Completed", "CompletedWithWarnings") for status in statuses):
                return True, statuses
        time.sleep(15)
    return False, ["timeout"]


def job_ids():
    jobs = az("dataprotection", "job", "list", "-g", GROUP, "-v", VAULT) or []
    return {(job.get("name") or job.get("id")) for job in jobs if job.get("name") or job.get("id")}


def latest_recovery_point():
    points = az(
        "dataprotection", "recovery-point", "list",
        "--backup-instance-name", INSTANCE,
        "-g", GROUP, "--vault-name", VAULT,
    )
    if not isinstance(points, list) or not points:
        return None
    def stamp(item):
        props = item.get("properties") or item
        return props.get("recoveryPointTime") or ""
    return sorted(points, key=stamp)[-1]


def recovery_point_id(point):
    props = (point or {}).get("properties") or point or {}
    return props.get("recoveryPointId") or (point or {}).get("name")


def zones_of(resource):
    zones = (resource or {}).get("zones")
    return zones if zones else None


def write_fingerprints(payload):
    FINGERPRINTS.parent.mkdir(parents=True, exist_ok=True)
    FINGERPRINTS.write_text(json.dumps(payload, indent=2) + "\n")
    mac_copy = pathlib.Path.home() / ".azure-landing-zone-pipeline" / "disk-restore-fingerprints.json"
    mac_copy.parent.mkdir(parents=True, exist_ok=True)
    mac_copy.write_text(json.dumps(payload, indent=2) + "\n")


MOUNT_AND_WRITE = f"""
set -euo pipefail
DEV=/dev/disk/azure/scsi1/lun0
if [ ! -b "$DEV" ]; then echo MISSING_DISK; exit 1; fi
sudo mkdir -p {MOUNT}
if ! sudo blkid "$DEV" >/dev/null 2>&1; then
  sudo mkfs.ext4 -F "$DEV"
fi
if ! mountpoint -q {MOUNT}; then
  sudo mount "$DEV" {MOUNT}
fi
printf '%s\n' '{KEEP_BODY}' | sudo tee {MOUNT}/{KEEP} >/dev/null
printf '%s\n' '{OVERWRITE_BODY}' | sudo tee {MOUNT}/{OVERWRITE} >/dev/null
printf '%s\n' '{DELETE_BODY}' | sudo tee {MOUNT}/{DELETE} >/dev/null
sync
sudo sha256sum {MOUNT}/{KEEP} {MOUNT}/{OVERWRITE} {MOUNT}/{DELETE}
"""

DAMAGE = f"""
set -euo pipefail
printf '%s\n' '{OVERWRITE_AFTER}' | sudo tee {MOUNT}/{OVERWRITE} >/dev/null
sudo rm -f {MOUNT}/{DELETE}
sync
sudo sha256sum {MOUNT}/{KEEP} {MOUNT}/{OVERWRITE}
if [ -e {MOUNT}/{DELETE} ]; then echo DELETE_STILL_PRESENT; exit 1; fi
echo DELETED
"""

READ_HASHES = f"""
set -euo pipefail
DEV=/dev/disk/azure/scsi1/lun0
if [ ! -b "$DEV" ]; then echo MISSING_DISK; exit 1; fi
sudo mkdir -p {MOUNT}
if ! mountpoint -q {MOUNT}; then
  sudo mount "$DEV" {MOUNT}
fi
sudo sha256sum {MOUNT}/{KEEP} {MOUNT}/{OVERWRITE} {MOUNT}/{DELETE}
"""

UNMOUNT = f"""
set -euo pipefail
if mountpoint -q {MOUNT}; then
  sudo umount {MOUNT}
fi
echo UNMOUNTED
"""


def restore_to_original():
    """Detach disk-restored if present and reattach disk-data at LUN 0."""
    step(90, "cleanup: unmount, detach disk-restored, reattach disk-data")
    run_command(UNMOUNT)
    machine = az("vm", "show", "-g", GROUP, "-n", VM) or {}
    names = attached_disks(machine)
    if RESTORED in names:
        ok, _ = az_ok("vm", "disk", "detach", "-g", GROUP, "--vm-name", VM, "--name", RESTORED, timeout=RUN_TIMEOUT)
        if not ok:
            print("FAIL  could not detach disk-restored")
            return False
    machine = az("vm", "show", "-g", GROUP, "-n", VM) or {}
    names = attached_disks(machine)
    if DISK not in names:
        ok, _ = az_ok(
            "vm", "disk", "attach",
            "-g", GROUP, "--vm-name", VM, "--name", DISK, "--lun", "0",
            timeout=RUN_TIMEOUT,
        )
        if not ok:
            print("FAIL  could not reattach disk-data")
            return False
    machine = az("vm", "show", "-g", GROUP, "-n", VM) or {}
    names = attached_disks(machine)
    if names != [DISK]:
        print(f"FAIL  data disks after cleanup: {names}")
        return False
    print("cleanup: disk-data is attached, disk-restored is not")
    return True


def preflight(dry_run):
    step(1, "preflight: sign-in, machine, disks, vault, instance")
    if az("account", "show") is None:
        return fail("az is not signed in")
    machine = az("vm", "show", "-g", GROUP, "-n", VM)
    if not machine or machine.get("name") != VM:
        return fail("vm-disk is missing")
    disk = az("disk", "show", "-g", GROUP, "-n", DISK)
    if not disk or disk.get("name") != DISK:
        return fail("disk-data is missing")
    names = attached_disks(machine)
    if names != [DISK]:
        return fail(f"expected only disk-data attached, found {names}")
    restored = az("disk", "show", "-g", GROUP, "-n", RESTORED)
    if restored:
        return fail("disk-restored already exists")
    vault = az("dataprotection", "backup-vault", "show", "-g", GROUP, "-v", VAULT)
    if not vault or vault.get("name") != VAULT:
        return fail("bvault-disk is missing")
    instance = az(
        "dataprotection", "backup-instance", "show",
        "-g", GROUP, "--vault-name", VAULT, "-n", INSTANCE,
    )
    if not instance:
        return fail("backup-disk-data is missing")
    state = protection_state(instance)
    if state != "ProtectionConfigured":
        return fail(f"protection state is {state}")
    if zones_of(machine) != zones_of(disk):
        return fail("vm-disk and disk-data zones differ")
    print(f"preflight ok; dry-run={str(dry_run).lower()}; zone={zones_of(machine)}")
    return 0


def dry_run():
    code = preflight(True)
    if code:
        return code
    step(2, "dry-run: would mount disk-data and write made-up files")
    step(3, "dry-run: would save SHA-256 fingerprints on the Mac and in the repo")
    step(4, "dry-run: would take an on-demand backup and wait")
    step(5, "dry-run: would overwrite overwrite.txt and delete delete.txt")
    step(6, "dry-run: would restore that recovery point to disk-restored")
    step(7, "dry-run: would attach disk-restored and compare fingerprints")
    step(8, "dry-run: would detach disk-restored and reattach disk-data")
    print("dry-run: changed nothing")
    return 0


def live_run():
    started = time.time()
    start_stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started))
    cleanup_needed = False
    try:
        code = preflight(False)
        if code:
            return code

        step(2, "mount disk-data and write made-up files")
        hashes = parse_hashes(run_command(MOUNT_AND_WRITE))
        want = expected_fingerprints()
        cleanup_needed = True
        if hashes != want:
            return fail(f"guest fingerprints {hashes}")

        step(3, "save SHA-256 fingerprints on the Mac and in the repo")
        write_fingerprints({"files": want, "started": start_stamp})

        step(4, "on-demand backup and wait")
        before = job_ids()
        ok, _ = az_ok(
            "dataprotection", "backup-instance", "adhoc-backup",
            "--rule-name", RULE,
            "-g", GROUP, "--vault-name", VAULT, "-n", INSTANCE,
            timeout=BACKUP_TIMEOUT,
        )
        if not ok:
            waited, statuses = wait_for_jobs(before, BACKUP_TIMEOUT)
            if not waited:
                return fail(f"backup job {statuses}")
        point = latest_recovery_point()
        point_id = recovery_point_id(point)
        if not point_id:
            return fail("no recovery point after backup")

        step(5, "overwrite one file and delete one file")
        damaged = run_command(DAMAGE) or ""
        if "DELETED" not in damaged:
            return fail("damage step did not delete the file")

        step(6, "restore that recovery point to disk-restored")
        account = az("account", "show") or {}
        subscription = account.get("id")
        location = (az("vm", "show", "-g", GROUP, "-n", VM) or {}).get("location")
        if not subscription or not location:
            return fail("could not read restore target facts")
        target = (
            f"/subscriptions/{subscription}/resourceGroups/{GROUP}"
            f"/providers/Microsoft.Compute/disks/{RESTORED}"
        )
        with tempfile.TemporaryDirectory() as tmp:
            request_path = pathlib.Path(tmp) / "restore.json"
            request = az(
                "dataprotection", "backup-instance", "restore", "initialize-for-data-recovery",
                "--datasource-type", "AzureDisk",
                "--restore-location", location,
                "--source-datastore", "OperationalStore",
                "--target-resource-id", target,
                "--recovery-point-id", point_id,
            )
            if not isinstance(request, dict):
                return fail("could not build the restore request")
            request_path.write_text(json.dumps(request))
            restore_started = time.time()
            ok, _ = az_ok(
                "dataprotection", "backup-instance", "restore", "trigger",
                "-g", GROUP, "--vault-name", VAULT, "-n", INSTANCE,
                "--restore-request-object", str(request_path),
                timeout=RESTORE_TIMEOUT,
            )
            restore_finished = time.time()
        if not ok:
            return fail("restore trigger failed")
        restored = az("disk", "show", "-g", GROUP, "-n", RESTORED)
        if not restored or restored.get("name") != RESTORED:
            return fail("disk-restored was not created")
        machine = az("vm", "show", "-g", GROUP, "-n", VM) or {}
        if zones_of(restored) != zones_of(machine):
            return fail("disk-restored zone does not match vm-disk")
        extras = [
            item.get("name")
            for item in (az("disk", "list", "-g", GROUP) or [])
            if (item.get("name") or "").startswith("disk-restored")
        ]
        if extras != [RESTORED]:
            return fail(f"restored disks {extras}")

        step(7, "detach disk-data, attach disk-restored, compare fingerprints")
        run_command(UNMOUNT)
        ok, _ = az_ok("vm", "disk", "detach", "-g", GROUP, "--vm-name", VM, "--name", DISK, timeout=RUN_TIMEOUT)
        if not ok:
            return fail("could not detach disk-data")
        ok, _ = az_ok(
            "vm", "disk", "attach",
            "-g", GROUP, "--vm-name", VM, "--name", RESTORED, "--lun", "0",
            timeout=RUN_TIMEOUT,
        )
        if not ok:
            return fail("could not attach disk-restored")
        restored_hashes = parse_hashes(run_command(READ_HASHES))
        if restored_hashes != want:
            return fail(f"restored fingerprints {restored_hashes}")
        minutes = round((restore_finished - restore_started) / 60, 2)
        finished = time.time()
        finish_stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(finished))
        write_fingerprints({
            "files": want,
            "started": start_stamp,
            "restore_started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(restore_started)),
            "restore_finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(restore_finished)),
            "restore_minutes": minutes,
            "finished": finish_stamp,
        })
        print(f"restore minutes: {minutes}")
        return 0
    finally:
        if cleanup_needed:
            restore_to_original()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Disk restore test. --dry-run changes nothing.")
    parser.add_argument("--dry-run", action="store_true", help="Read Azure and print the steps. Change nothing.")
    args = parser.parse_args(argv)
    if args.dry_run:
        return dry_run()
    return live_run()


if __name__ == "__main__":
    sys.exit(main())
