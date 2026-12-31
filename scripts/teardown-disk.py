#!/usr/bin/env python3
"""Stop disk backup, delete recovery points, and remove a restored disk.

Runs in lab-teardown before terraform destroy, as id-teardown.
Prints step names only. Does not print ids, error text, or secrets.
Lab Teardown is */read and */delete. Stop protection is an action, so
that step may be refused. Delete of the backup instance is the step
that removes recovery points. Snapshot and restored-disk deletes are
*/delete on the copies group and the lab group.
"""
import json
import subprocess
import sys

SUFFIX = "zeon01"
GROUP = f"rg-disk-{SUFFIX}"
COPIES = f"rg-diskcopies-{SUFFIX}"
VAULT = "bvault-disk"
RESTORED = "disk-restored"
AZ_TIMEOUT = 60


def az(*args):
    try:
        run = subprocess.run(
            ["az", *args, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=AZ_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if run.returncode != 0:
        return None, "failed"
    if not run.stdout.strip():
        return {}, None
    try:
        return json.loads(run.stdout), None
    except json.JSONDecodeError:
        return None, "failed"


def az_ok(*args):
    data, err = az(*args)
    return err is None, data


def main():
    vault, vault_err = az("dataprotection", "backup-vault", "show", "-g", GROUP, "-v", VAULT)
    if vault_err or not vault:
        print("No backup vault to clean.")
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
            deleted, _ = az_ok(
                "dataprotection", "backup-instance", "delete",
                "-g", GROUP, "--vault-name", VAULT, "-n", name, "--yes",
            )
            if deleted:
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
        deleted, _ = az_ok("snapshot", "delete", "-g", COPIES, "-n", name)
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
        deleted, _ = az_ok("disk", "delete", "-g", COPIES, "-n", name, "--yes")
        if not deleted:
            print(f"Could not delete copies-group disk {name}.")
            return 1
        print(f"Deleted copies-group disk {name}.")

    restored, _ = az("disk", "show", "-g", GROUP, "-n", RESTORED)
    if restored:
        deleted, _ = az_ok("disk", "delete", "-g", GROUP, "-n", RESTORED, "--yes")
        if not deleted:
            print(f"Could not delete {RESTORED}.")
            return 1
        print(f"Deleted {RESTORED}.")
    else:
        print(f"No {RESTORED} disk to remove.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
