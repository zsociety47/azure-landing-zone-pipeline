#!/usr/bin/env python3
"""Overwrite and delete files on disk-data, restore, and compare fingerprints.

Run from the Mac with Azure CLI signed in. Uses Run Command. No inbound
access and no new roles. Prints each step. Fails closed. --dry-run reads
Azure and changes nothing.

vm-disk uses the NVMe controller. LUN 0 is /dev/disk/azure/data/by-lun/0,
not /dev/disk/azure/scsi1/lun0. The script refuses to format unless that
device is 4 GB, has no partitions, is not mounted, and is not the OS disk.

Azure Run Command starts guest scripts with /bin/sh, which is dash on this
image. dash rejects `set -o pipefail`. Every guest script is therefore
piped to bash through a quoted here-document. Each guest script must print
a final OK marker. The Mac script fails closed without it, and never
detaches a disk unless unmount reported OK.

Always ends by detaching disk-restored and reattaching disk-data, also
after a failure, so teardown and Terraform still work. Only one restored
disk may exist, named disk-restored.

Does not print subscription ids, principal ids, or keys.
"""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime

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
LUN_PATH = "/dev/disk/azure/data/by-lun/0"
OS_PATH = "/dev/disk/azure/os"
FINGERPRINTS = pathlib.Path(__file__).resolve().parent.parent / "docs" / "proofs" / "disk-restore-fingerprints.json"
READ_TIMEOUT = 60
RUN_TIMEOUT = 300
BACKUP_TIMEOUT = 1800
RESTORE_TIMEOUT = 1800
DONE = ("Completed", "CompletedWithWarnings")
FAILED = ("Failed", "Cancelled")

KEEP = "keep.txt"
OVERWRITE = "overwrite.txt"
DELETE = "delete.txt"
KEEP_BODY = "disk-keep-v1"
OVERWRITE_BODY = "disk-overwrite-v1"
DELETE_BODY = "disk-delete-v1"
OVERWRITE_AFTER = "disk-overwrite-v2"
GUEST_DELIMITER = "DISK_RESTORE_GUEST"
GUID = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
SUBSCRIPTION_PATH = re.compile(r"/subscriptions/[^/\s]+")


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
        KEEP: sha256_text(KEEP_BODY + "\n"),
        OVERWRITE: sha256_text(OVERWRITE_BODY + "\n"),
        DELETE: sha256_text(DELETE_BODY + "\n"),
    }


def bash_wrapper(script):
    """Run Command starts dash. Pipe the guest script to bash."""
    body = (script or "").strip() + "\n"
    if GUEST_DELIMITER in body:
        raise ValueError("guest script contains the wrapper delimiter")
    return (
        f"bash <<'{GUEST_DELIMITER}'\n"
        f"{body}"
        f"{GUEST_DELIMITER}\n"
        'status=$?\n'
        'if [ "$status" -eq 0 ]; then echo OK; fi\n'
        'exit "$status"\n'
    )


def split_run_output(message):
    stdout, stderr = message or "", ""
    if "[stdout]" in stdout:
        rest = stdout.split("[stdout]", 1)[1]
        if "[stderr]" in rest:
            stdout, stderr = rest.split("[stderr]", 1)
        else:
            stdout, stderr = rest, ""
    return stdout, stderr


def redact(text):
    cleaned = GUID.sub("[id]", text or "")
    return SUBSCRIPTION_PATH.sub("/subscriptions/[id]", cleaned)


def guest_ok(stdout):
    return any(line.strip() == "OK" for line in (stdout or "").splitlines())


def run_command(script):
    result = az(
        "vm", "run-command", "invoke",
        "-g", GROUP, "-n", VM,
        "--command-id", "RunShellScript",
        "--scripts", bash_wrapper(script),
        timeout=RUN_TIMEOUT,
    )
    if not isinstance(result, dict):
        print("FAIL  guest stderr: Run Command returned no output")
        return None
    text = "\n".join(item.get("message") or "" for item in result.get("value") or [])
    stdout, stderr = split_run_output(text)
    if not guest_ok(stdout):
        printed = redact(stderr).strip() or "guest script did not print OK"
        print(f"FAIL  guest stderr: {printed}")
        return None
    return stdout


def unmount_disk():
    """Unmount the data disk. Detach only after this reports OK."""
    text = run_command(UNMOUNT) or ""
    return "UNMOUNTED" in text and guest_ok(text)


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


def job_props(job):
    return (job or {}).get("properties") or job or {}


def job_id_of(job):
    props = job_props(job)
    for key in ("jobId", "job_id"):
        if props.get(key):
            return str(props[key])
        if (job or {}).get(key):
            return str(job[key])
    name = (job or {}).get("name")
    return str(name) if name else None


def job_status(job):
    props = job_props(job)
    return props.get("status") or (job or {}).get("status")


def job_operation(job):
    props = job_props(job)
    return props.get("operation") or (job or {}).get("operation") or ""


def job_category(job):
    props = job_props(job)
    return props.get("operationCategory") or (job or {}).get("operationCategory") or ""


def job_user_triggered(job):
    props = job_props(job)
    if "isUserTriggered" in props:
        return props.get("isUserTriggered")
    return (job or {}).get("isUserTriggered")


def is_ondemand_backup(job):
    """True for the ad-hoc backup. A scheduled hourly backup does not count."""
    operation = job_operation(job)
    if operation == "ScheduledBackup":
        return False
    if job_user_triggered(job) is False:
        return False
    if operation == "OnDemandBackup":
        return True
    return operation == "Backup" and job_user_triggered(job) is True


def is_restore_job(job):
    operation = job_operation(job)
    return operation == "Restore" or operation.startswith("Restore") or job_category(job) == "Restore"


def list_jobs():
    jobs = az("dataprotection", "job", "list", "-g", GROUP, "-v", VAULT)
    return jobs if isinstance(jobs, list) else []


def find_job(job_id):
    if not job_id:
        return None
    shown = az(
        "dataprotection", "job", "show",
        "-g", GROUP, "-v", VAULT, "--job-id", job_id,
    )
    if shown:
        return shown
    for job in list_jobs():
        if job_id_of(job) == job_id:
            return job
    return None


def new_job_id(before_ids, kind):
    """The one new job of this kind. A scheduled hourly backup cannot match."""
    matches = []
    for job in list_jobs():
        ident = job_id_of(job)
        if not ident or ident in before_ids:
            continue
        if kind == "backup" and not is_ondemand_backup(job):
            continue
        if kind == "restore" and not is_restore_job(job):
            continue
        matches.append(job)
    if len(matches) != 1:
        return None
    return job_id_of(matches[0])


def wait_for_new_job_id(before_ids, kind, timeout=120):
    """Wait until the triggered job appears. Other jobs do not count."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        ident = new_job_id(before_ids, kind)
        if ident:
            return ident
        time.sleep(5)
    return None


def wait_for_job(job_id, timeout):
    """Wait until this job ID finishes. Other jobs, including hourly backups, do not count."""
    if not job_id:
        return False, "missing job id"
    deadline = time.time() + timeout
    last = "missing"
    while time.time() < deadline:
        job = find_job(job_id)
        last = job_status(job) or "missing"
        if last in FAILED:
            return False, last
        if last in DONE:
            return True, last
        time.sleep(15)
    return False, last or "timeout"


def parse_time(value):
    text = (value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    if "." in text:
        head, rest = text.split(".", 1)
        frac = ""
        zone = ""
        for index, char in enumerate(rest):
            if char.isdigit():
                frac += char
            else:
                zone = rest[index:]
                break
        text = f"{head}.{(frac + '000000')[:6]}{zone}"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def recovery_point_time(point):
    props = (point or {}).get("properties") or point or {}
    return props.get("recoveryPointTime") or ""


def recovery_point_id(point):
    props = (point or {}).get("properties") or point or {}
    return props.get("recoveryPointId") or (point or {}).get("name")


def recovery_point_after(written_at):
    """Latest recovery point whose time is newer than the file write."""
    points = az(
        "dataprotection", "recovery-point", "list",
        "--backup-instance-name", INSTANCE,
        "-g", GROUP, "--vault-name", VAULT,
    )
    if not isinstance(points, list) or not points:
        return None
    written = parse_time(written_at)
    if written is None:
        return None
    newer = []
    for point in points:
        stamped = parse_time(recovery_point_time(point))
        if stamped is not None and stamped > written:
            newer.append(point)
    if not newer:
        return None
    return sorted(newer, key=lambda point: parse_time(recovery_point_time(point)))[-1]


def zones_of(resource):
    zones = (resource or {}).get("zones")
    return zones if zones else None


def write_fingerprints(payload):
    FINGERPRINTS.parent.mkdir(parents=True, exist_ok=True)
    FINGERPRINTS.write_text(json.dumps(payload, indent=2) + "\n")
    mac_copy = pathlib.Path.home() / ".azure-landing-zone-pipeline" / "disk-restore-fingerprints.json"
    mac_copy.parent.mkdir(parents=True, exist_ok=True)
    mac_copy.write_text(json.dumps(payload, indent=2) + "\n")


DISK_GUARD = f"""
LUN="{LUN_PATH}"
OSLINK="{OS_PATH}"
if [ ! -e "$LUN" ]; then echo MISSING_DISK; exit 1; fi
DEV=$(readlink -f "$LUN")
OSDEV=$(readlink -f "$OSLINK")
if [ -z "$DEV" ] || [ ! -b "$DEV" ]; then echo MISSING_DISK; exit 1; fi
if [ "$DEV" = "$OSDEV" ]; then echo IS_OS_DISK; exit 1; fi
SIZE=$(lsblk -ndo SIZE "$DEV" | tr -d ' ')
if [ "$SIZE" != "4G" ]; then echo "BAD_SIZE $SIZE"; exit 1; fi
PARTS=$(lsblk -nr -o TYPE "$DEV" | awk '$1=="part"' | wc -l | tr -d ' ')
if [ "$PARTS" != "0" ]; then echo HAS_PARTITIONS; exit 1; fi
MOUNTED=$(lsblk -ndo MOUNTPOINT "$DEV" | tr -d ' ')
if [ -n "$MOUNTED" ] && [ "$MOUNTED" != "{MOUNT}" ]; then echo "MOUNTED_ELSEWHERE $MOUNTED"; exit 1; fi
"""

MOUNT_AND_WRITE = f"""
set -euo pipefail
{DISK_GUARD}
sudo mkdir -p {MOUNT}
if ! sudo blkid "$DEV" >/dev/null 2>&1; then
  if [ -n "$MOUNTED" ]; then echo MOUNTED; exit 1; fi
  sudo mkfs.ext4 -F "$DEV"
fi
if ! mountpoint -q {MOUNT}; then
  sudo mount "$DEV" {MOUNT}
fi
printf '%s\\n' '{KEEP_BODY}' | sudo tee {MOUNT}/{KEEP} >/dev/null
printf '%s\\n' '{OVERWRITE_BODY}' | sudo tee {MOUNT}/{OVERWRITE} >/dev/null
printf '%s\\n' '{DELETE_BODY}' | sudo tee {MOUNT}/{DELETE} >/dev/null
sync
sudo sha256sum {MOUNT}/{KEEP} {MOUNT}/{OVERWRITE} {MOUNT}/{DELETE}
"""

DAMAGE = f"""
set -euo pipefail
printf '%s\\n' '{OVERWRITE_AFTER}' | sudo tee {MOUNT}/{OVERWRITE} >/dev/null
sudo rm -f {MOUNT}/{DELETE}
sync
sudo sha256sum {MOUNT}/{KEEP} {MOUNT}/{OVERWRITE}
if [ -e {MOUNT}/{DELETE} ]; then echo DELETE_STILL_PRESENT; exit 1; fi
echo DELETED
"""

READ_HASHES = f"""
set -euo pipefail
{DISK_GUARD}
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

GUEST_SCRIPTS = (MOUNT_AND_WRITE, DAMAGE, READ_HASHES, UNMOUNT)


def restore_to_original():
    """Detach disk-restored if present and reattach disk-data at LUN 0."""
    step(90, "cleanup: unmount, detach disk-restored, reattach disk-data")
    if not unmount_disk():
        print("FAIL  unmount did not report OK; disk was not detached")
        return False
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
    step(4, "dry-run: would take an on-demand backup and wait for that job")
    step(5, "dry-run: would overwrite overwrite.txt and delete delete.txt")
    step(6, "dry-run: would restore that recovery point to disk-restored and wait for that job")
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
        written_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if hashes != want:
            return fail(f"guest fingerprints {hashes}")

        step(3, "save SHA-256 fingerprints on the Mac and in the repo")
        write_fingerprints({"files": want, "started": start_stamp, "files_written": written_at})

        step(4, "on-demand backup and wait for that job")
        before = {job_id_of(job) for job in list_jobs() if job_id_of(job)}
        ok, started_job = az_ok(
            "dataprotection", "backup-instance", "adhoc-backup",
            "--rule-name", RULE,
            "-g", GROUP, "--vault-name", VAULT, "-n", INSTANCE,
            "--no-wait",
            timeout=READ_TIMEOUT,
        )
        if not ok:
            return fail("backup trigger failed")
        backup_job_id = job_id_of(started_job) or wait_for_new_job_id(before, "backup")
        waited, status = wait_for_job(backup_job_id, BACKUP_TIMEOUT)
        if not waited:
            return fail(f"backup job {backup_job_id} {status}")
        point = recovery_point_after(written_at)
        point_id = recovery_point_id(point)
        if not point_id:
            return fail("no recovery point newer than the test files")

        step(5, "overwrite one file and delete one file")
        damaged = run_command(DAMAGE) or ""
        if "DELETED" not in damaged or not guest_ok(damaged):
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
            before_restore = {job_id_of(job) for job in list_jobs() if job_id_of(job)}
            restore_started = time.time()
            ok, started_restore = az_ok(
                "dataprotection", "backup-instance", "restore", "trigger",
                "-g", GROUP, "--vault-name", VAULT, "-n", INSTANCE,
                "--restore-request-object", str(request_path),
                "--no-wait",
                timeout=READ_TIMEOUT,
            )
            if not ok:
                return fail("restore trigger failed")
            restore_job_id = job_id_of(started_restore) or wait_for_new_job_id(before_restore, "restore")
            waited, status = wait_for_job(restore_job_id, RESTORE_TIMEOUT)
            restore_finished = time.time()
        if not waited:
            return fail(f"restore job {restore_job_id} {status}")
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
        if not unmount_disk():
            return fail("unmount did not report OK; disk was not detached")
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
            "files_written": written_at,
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
