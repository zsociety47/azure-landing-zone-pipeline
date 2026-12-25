#!/usr/bin/env python3
"""Reads the live backup root after apply and prints PASS or FAIL.

Needs: az signed in. Output: numbered lines. Exit 0 if all pass, 1 otherwise.
Side effects: none. Does not print addresses, account ids, or keys.
"""
import json
import subprocess
import sys

SUFFIX = "zeon01"
GROUP = f"rg-backup-{SUFFIX}"
ACCOUNT = f"stbackup{SUFFIX}"
CONTAINER = "files"
LOGIC = "logic-backup-daily"
FAILED_ALERT = "alert-logic-backup-daily-failed"
STOPPED_ALERT = "alert-backup-uploads-stopped"
TAGS = {"owner", "project", "expires-on"}

failed = False


def az(*args):
    run = subprocess.run(["az", *args, "-o", "json"], capture_output=True, text=True)
    if run.returncode != 0 or not run.stdout.strip():
        return None
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        return None


def check(number, label, ok, found="nothing or not as declared"):
    global failed
    print(f"{number:02d}  {label}: " + ("PASS" if ok else f"FAIL (found {found})"))
    failed = failed or not ok


def main():
    global failed
    failed = False
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    account = az("storage", "account", "show", "-g", GROUP, "-n", ACCOUNT) or {}
    check(1, f"{ACCOUNT} exists in {GROUP}", account.get("name") == ACCOUNT, account.get("name"))
    check(2, "replication is GRS", account.get("sku", {}).get("name") == "Standard_GRS",
          account.get("sku", {}).get("name"))
    check(3, "shared keys are off", account.get("allowSharedKeyAccess") is False,
          account.get("allowSharedKeyAccess"))
    check(4, "public blob access is off", account.get("allowBlobPublicAccess") is False,
          account.get("allowBlobPublicAccess"))
    check(5, "minimum TLS is 1.2", account.get("minimumTlsVersion") == "TLS1_2",
          account.get("minimumTlsVersion"))
    tags = set((account.get("tags") or {}))
    check(6, "account tags include owner, project, expires-on", TAGS <= tags, sorted(tags))

    blob = az("storage", "account", "blob-service-properties", "show",
              "--account-name", ACCOUNT, "-g", GROUP) or {}
    delete_days = ((blob.get("deleteRetentionPolicy") or {}).get("days"))
    container_days = ((blob.get("containerDeleteRetentionPolicy") or {}).get("days"))
    check(7, "versioning is on", blob.get("isVersioningEnabled") is True,
          blob.get("isVersioningEnabled"))
    check(8, "blob soft delete is 30 days", delete_days == 30, delete_days)
    check(9, "container soft delete is 30 days", container_days == 30, container_days)

    box = az("storage", "container-rm", "show", "--storage-account", ACCOUNT,
             "-n", CONTAINER, "-g", GROUP)
    check(10, f"container {CONTAINER} exists", box is not None)

    policy = az("storage", "account", "management-policy", "show",
                "--account-name", ACCOUNT, "-g", GROUP) or {}
    rules = ((policy.get("policy") or {}).get("rules")) or []
    rule = rules[0] if rules else {}
    actions = ((rule.get("definition") or {}).get("actions")) or {}
    base = actions.get("baseBlob") or {}
    version = actions.get("version") or {}
    check(11, "lifecycle cool 30, archive 90, delete 365, old versions 365",
          base.get("tierToCool", {}).get("daysAfterModificationGreaterThan") == 30
          and base.get("tierToArchive", {}).get("daysAfterModificationGreaterThan") == 90
          and base.get("delete", {}).get("daysAfterModificationGreaterThan") == 365
          and version.get("delete", {}).get("daysAfterCreationGreaterThan") == 365,
          {"base": base, "version": version})

    geo = az("storage", "account", "show", "-g", GROUP, "-n", ACCOUNT,
             "--expand", "geoReplicationStats") or {}
    last_sync = ((geo.get("geoReplicationStats") or {}).get("lastSyncTime"))
    check(12, "GRS last sync time is present", bool(last_sync), "missing")

    logic = az("logic", "workflow", "show", "-g", GROUP, "-n", LOGIC)
    check(13, f"{LOGIC} exists", logic is not None)
    failed_alert = az("monitor", "metrics", "alert", "show", "-g", GROUP, "-n", FAILED_ALERT)
    check(14, f"{FAILED_ALERT} exists", failed_alert is not None)
    stopped = az("monitor", "scheduled-query", "show", "-g", GROUP, "-n", STOPPED_ALERT)
    scopes = (stopped or {}).get("scopes") or []
    scoped_to_account = any(ACCOUNT.lower() in str(scope).lower() for scope in scopes)
    check(15, f"{STOPPED_ALERT} is scoped to {ACCOUNT}", scoped_to_account,
          "not scoped to the storage account")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
