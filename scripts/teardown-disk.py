#!/usr/bin/env python3
"""Stop disk backup, delete recovery points, and remove the restored disk and VM.

Runs in lab-teardown before terraform destroy, as id-teardown.
Prints step names only. Does not print ids, error text, or secrets.
Lab Teardown is */read and */delete. Stop protection is an action, so
that step may be refused. Delete of the backup instance is the step
that removes recovery points. After delete, a missing instance counts
as done, even if the command-line tool reported a failure. Snapshot
and restored-disk deletes are */delete on the copies group and the
lab group.
Deleting vm-disk uses the existing delete right, so the data disk does
not need a virtual machine write. The OS disk delete option is Detach,
so the OS disk is deleted after the VM is gone. disk-data stays for
Terraform. This VM step runs even when the backup vault is already gone.
--dry-run prints what the VM step would delete and changes nothing.
Only a real not-found may print that the vault is already gone. Any
other read or delete failure exits 1. Long deletes may take more than
60 seconds.
"""
import json
import re
import subprocess
import sys
import time

SUFFIX = "zeon01"
GROUP = f"rg-disk-{SUFFIX}"
COPIES = f"rg-diskcopies-{SUFFIX}"
VAULT = "bvault-disk"
RESTORED = "disk-restored"
VM = "vm-disk"
DATA_DISK = "disk-data"
OS_DISK_PREFIX = "vm-disk_OsDisk_"
READ_TIMEOUT = 60
DELETE_TIMEOUT = 600
POLL_SECONDS = 10
NOT_FOUND = re.compile(
    r"ResourceNotFound|ResourceGroupNotFound|\(NotFound\)|was not found|could not be found",
    re.IGNORECASE,
)


def az(*args, timeout=READ_TIMEOUT):
    try:
        run = subprocess.run(
            ["az", *args, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, "timeout"
    combined = f"{run.stderr or ''}\n{run.stdout or ''}"
    if run.returncode != 0:
        if NOT_FOUND.search(combined):
            return None, "not_found"
        return None, "failed"
    if not run.stdout.strip():
        return {}, None
    try:
        return json.loads(run.stdout), None
    except json.JSONDecodeError:
        return None, "failed"


def az_ok(*args, timeout=READ_TIMEOUT):
    data, err = az(*args, timeout=timeout)
    return err is None, data


def instance_gone(name):
    """True only when Azure says this backup instance is missing."""
    _, err = az(
        "dataprotection", "backup-instance", "show",
        "-g", GROUP, "--vault-name", VAULT, "-n", name,
    )
    return err == "not_found"


def wait_until_instance_gone(name, timeout=None):
    """Poll until the instance is missing, a read fails, or time runs out."""
    if timeout is None:
        timeout = DELETE_TIMEOUT
    deadline = time.time() + timeout
    while True:
        _, err = az(
            "dataprotection", "backup-instance", "show",
            "-g", GROUP, "--vault-name", VAULT, "-n", name,
        )
        if err == "not_found":
            return True
        if err:
            return False
        if time.time() >= deadline:
            return False
        time.sleep(POLL_SECONDS)


def wait_until_gone(show_args, timeout=None):
    """Poll one show call until Azure says the resource is missing."""
    if timeout is None:
        timeout = DELETE_TIMEOUT
    deadline = time.time() + timeout
    while True:
        _, err = az(*show_args)
        if err == "not_found":
            return True
        if err:
            return False
        if time.time() >= deadline:
            return False
        time.sleep(POLL_SECONDS)


def os_disk_name(vm):
    profile = (vm or {}).get("storageProfile") or {}
    os_disk = profile.get("osDisk") or {}
    name = os_disk.get("name")
    if isinstance(name, str) and name.startswith(OS_DISK_PREFIX):
        return name
    return None


def leftover_os_disks():
    disks, err = az("disk", "list", "-g", GROUP)
    if err or not isinstance(disks, list):
        return None, "failed"
    names = [
        item.get("name")
        for item in disks
        if isinstance(item.get("name"), str) and item.get("name").startswith(OS_DISK_PREFIX)
    ]
    return names, None


def plan_vm_delete():
    """Read what the VM step would delete. Does not delete."""
    vm, vm_err = az("vm", "show", "-g", GROUP, "-n", VM)
    if vm_err == "not_found":
        names, list_err = leftover_os_disks()
        if list_err:
            return None, "Could not list leftover OS disks."
        if len(names) > 1:
            return None, "More than one leftover OS disk."
        return {"vm": False, "os_disk": len(names) == 1}, None
    if vm_err or not vm:
        return None, "Could not read vm-disk."
    if not os_disk_name(vm):
        return None, "Could not read the OS disk name."
    return {"vm": True, "os_disk": True}, None


def delete_named_disk(name):
    _, delete_err = az("disk", "delete", "-g", GROUP, "-n", name, "--yes", timeout=DELETE_TIMEOUT)
    gone = delete_err == "not_found"
    if not gone:
        _, show_err = az("disk", "show", "-g", GROUP, "-n", name)
        gone = show_err == "not_found"
    if not gone:
        gone = wait_until_gone(("disk", "show", "-g", GROUP, "-n", name))
    return gone


def remove_vm_and_os_disk():
    plan, plan_err = plan_vm_delete()
    if plan_err:
        print(plan_err)
        return 1
    os_name = None
    if plan["vm"]:
        vm, vm_err = az("vm", "show", "-g", GROUP, "-n", VM)
        if vm_err or not vm:
            print("Could not read vm-disk.")
            return 1
        os_name = os_disk_name(vm)
        if not os_name:
            print("Could not read the OS disk name.")
            return 1
        _, delete_err = az("vm", "delete", "-g", GROUP, "-n", VM, "--yes", timeout=DELETE_TIMEOUT)
        gone = delete_err == "not_found"
        if not gone:
            _, show_err = az("vm", "show", "-g", GROUP, "-n", VM)
            gone = show_err == "not_found"
        if not gone:
            gone = wait_until_gone(("vm", "show", "-g", GROUP, "-n", VM))
        if not gone:
            print("Could not delete vm-disk.")
            return 1
        print("Deleted vm-disk.")
    else:
        print("No vm-disk to remove.")
        names, list_err = leftover_os_disks()
        if list_err:
            print("Could not list leftover OS disks.")
            return 1
        if len(names) > 1:
            print("More than one leftover OS disk.")
            return 1
        os_name = names[0] if names else None
    if os_name:
        if not delete_named_disk(os_name):
            print("Could not delete the OS disk.")
            return 1
        print("Deleted the OS disk.")
    else:
        print("No OS disk to remove.")
    return 0


def dry_run():
    plan, plan_err = plan_vm_delete()
    if plan_err:
        print(plan_err)
        return 1
    if plan["vm"]:
        print("Would delete vm-disk.")
    else:
        print("Would not delete vm-disk.")
    if plan["os_disk"]:
        print("Would delete the OS disk.")
    else:
        print("Would not delete the OS disk.")
    print(f"Would leave {DATA_DISK}.")
    return 0


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if "--dry-run" in args:
        return dry_run()

    vault, vault_err = az("dataprotection", "backup-vault", "show", "-g", GROUP, "-v", VAULT)
    if vault_err == "not_found":
        print("No backup vault to clean.")
    elif vault_err or not vault:
        print("Could not read the backup vault.")
        return 1
    else:
        instances, list_err = az("dataprotection", "backup-instance", "list", "-g", GROUP, "-v", VAULT)
        if list_err or not isinstance(instances, list):
            print("Could not list backup instances.")
            return 1
        if not instances:
            print("No backup instance to stop.")
        for item in instances:
            name = item.get("name")
            if not name:
                continue
            stopped, _ = az_ok(
                "dataprotection", "backup-instance", "stop-protection",
                "-g", GROUP, "--vault-name", VAULT, "-n", name,
            )
            if stopped:
                print(f"Stopped backup instance {name}.")
            else:
                print(f"Stop protection refused or failed for {name}.")
            _, delete_err = az(
                "dataprotection", "backup-instance", "delete",
                "-g", GROUP, "--vault-name", VAULT, "-n", name, "--yes",
                timeout=DELETE_TIMEOUT,
            )
            gone = delete_err == "not_found" or instance_gone(name)
            if not gone:
                gone = wait_until_instance_gone(name)
            if gone:
                print(f"Deleted backup instance {name}.")
            else:
                print(f"Could not delete backup instance {name}.")
                return 1

        leftover, left_err = az("dataprotection", "backup-instance", "list", "-g", GROUP, "-v", VAULT)
        if left_err or (isinstance(leftover, list) and leftover):
            print("Backup instances remain after delete.")
            return 1

    snaps, snap_err = az("snapshot", "list", "-g", COPIES)
    if snap_err:
        print("Could not list copies-group snapshots.")
        return 1
    for item in snaps or []:
        name = item.get("name")
        if not name:
            continue
        deleted, _ = az_ok("snapshot", "delete", "-g", COPIES, "-n", name, timeout=DELETE_TIMEOUT)
        if not deleted:
            print(f"Could not delete snapshot {name}.")
            return 1
        print(f"Deleted snapshot {name}.")
    if snaps == []:
        print("No copies-group snapshots remain.")

    copies_disks, disk_err = az("disk", "list", "-g", COPIES)
    if disk_err:
        print("Could not list copies-group disks.")
        return 1
    for item in copies_disks or []:
        name = item.get("name")
        if not name:
            continue
        deleted, _ = az_ok("disk", "delete", "-g", COPIES, "-n", name, "--yes", timeout=DELETE_TIMEOUT)
        if not deleted:
            print(f"Could not delete copies-group disk {name}.")
            return 1
        print(f"Deleted copies-group disk {name}.")

    restored, restored_err = az("disk", "show", "-g", GROUP, "-n", RESTORED)
    if restored_err == "not_found":
        print(f"No {RESTORED} disk to remove.")
    elif restored_err:
        print(f"Could not read {RESTORED}.")
        return 1
    elif restored:
        deleted, _ = az_ok("disk", "delete", "-g", GROUP, "-n", RESTORED, "--yes", timeout=DELETE_TIMEOUT)
        if not deleted:
            print(f"Could not delete {RESTORED}.")
            return 1
        print(f"Deleted {RESTORED}.")
    else:
        print(f"No {RESTORED} disk to remove.")

    return remove_vm_and_os_disk()


if __name__ == "__main__":
    sys.exit(main())
