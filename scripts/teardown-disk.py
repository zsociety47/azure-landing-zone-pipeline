#!/usr/bin/env python3
"""Stop disk backup, delete recovery points, and remove a restored disk.

Runs in lab-teardown before terraform destroy, as id-teardown.
Prints step names only. Does not print ids, error text, or secrets.
Lab Teardown is */read and */delete. Stop protection is an action, so
that step may be refused. Delete of the backup instance is the step
that removes recovery points. After delete, a missing instance counts
as done, even if the command-line tool reported a failure. Snapshot
and restored-disk deletes are */delete on the copies group and the
lab group.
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


def main():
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
