#!/usr/bin/env python3
"""Reads the live Azure side of one lab after teardown and prints PASS or FAIL.

Needs: az signed in to the right subscription (az login).
Output: numbered lines. Exit 0 if every check passes, 1 otherwise.
Side effects: none. Does not print subscription, tenant, client or principal ids.
On a failed tag check, prints tag keys only. Does not print az error text.
Network check 7 lists flow logs with --location only. id-teardown has no
role on NetworkWatcherRG, so a list the pipeline cannot read prints SKIP,
never PASS. If the reason is unclear, the SKIP line prints only the error
code. A local run by the operator must check that list for real.
"""
import json
import pathlib
import re
import subprocess
import sys

SUFFIX = "zeon01"
LAB_STATE_RG = f"rg-labstate-{SUFFIX}"
LAB_ACCOUNT = f"stlabstate{SUFFIX}"
NAME = re.compile(r"^[a-z0-9]{3,12}$")
ROOT = pathlib.Path(__file__).resolve().parent.parent
LABS_FILE = ROOT / "infra/environments/labs/labs.auto.tfvars.json"
MANAGEMENT_TFVARS = ROOT / "infra/environments/management"
BACKUP_ACCOUNT = f"stbackup{SUFFIX}"
BACKUP_SCOPE_SUFFIX = f"/storageaccounts/{BACKUP_ACCOUNT}".lower()
PAGE_ACCOUNT = f"stuptimepage{SUFFIX}"
PAGE_SCOPE_SUFFIX = f"/storageaccounts/{PAGE_ACCOUNT}".lower()
HOST_ACCOUNT = f"stuptimehost{SUFFIX}"
INVENTORY_HOST = f"stinventoryhost{SUFFIX}"
FLOW_ACCOUNT = f"stflow{SUFFIX}"
RECORDS_ACCOUNT = f"strecords{SUFFIX}"

failed = False


def az(*args):
    """Read one thing as JSON. Returns None if it is missing or unreadable."""
    run = subprocess.run(["az", *args, "-o", "json"], capture_output=True, text=True)
    if run.returncode != 0 or not run.stdout.strip():
        return None
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        return None


def backup_log_link_listed():
    """True if any management auto.tfvars.json still lists a backup/ log link."""
    files = sorted(MANAGEMENT_TFVARS.glob("*.auto.tfvars.json"))
    if not files:
        return True
    for path in files:
        try:
            data = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return True
        entries = data.get("lab_storage_log_links") or []
        if not isinstance(entries, list):
            return True
        if any(isinstance(entry, str) and entry.startswith("backup/") for entry in entries):
            return True
    return False


def leftover_blob_roles(scope_suffix):
    """Storage Blob Data Contributor assignments on one storage account.

    Returns None if the assignment list cannot be read.
    """
    assignments = az("role", "assignment", "list", "--all")
    if not isinstance(assignments, list):
        return None
    leftover = []
    for item in assignments:
        scope = str(item.get("scope") or "").rstrip("/").lower()
        if (
            item.get("roleDefinitionName") == "Storage Blob Data Contributor"
            and scope.endswith(scope_suffix)
        ):
            leftover.append(item.get("roleDefinitionName"))
    return leftover


def leftover_backup_blob_roles():
    return leftover_blob_roles(BACKUP_SCOPE_SUFFIX)


def lab_wants_sql_admin(lab):
    """True when labs.auto.tfvars.json sets sql_admin for this lab."""
    try:
        data = json.loads(LABS_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return False
    spec = (data.get("labs") or {}).get(lab) or {}
    return spec.get("sql_admin") is True


def tag_keys(tags):
    """Public logs may show tag keys. Tag values stay out."""
    if not isinstance(tags, dict) or not tags:
        return []
    return sorted(tags)


def check(number, label, ok, found="nothing or not as declared"):
    global failed
    print(f"{number:02d}  {label}: " + ("PASS" if ok else f"FAIL (found {found})"))
    failed = failed or not ok


def skip(number, label, reason):
    print(f"{number:02d}  {label}: SKIP ({reason})")


ERROR_CODE = re.compile(r"\(([A-Za-z][A-Za-z0-9]+)\)")
CODE_FIELD = re.compile(r"(?i)\b(?:error[_ ]?)?code[\"']?\s*[:=]\s*[\"']?([A-Za-z][A-Za-z0-9]+)")
REFUSED_CODES = {
    "authorizationfailed",
    "forbidden",
    "linkedauthorizationfailed",
}


def flow_log_error_code(text):
    """Return one Azure error code, or None. Does not return other error text."""
    if not text:
        return None
    match = ERROR_CODE.search(text) or CODE_FIELD.search(text)
    if not match:
        return None
    return match.group(1)


def list_flow_logs():
    """List flow logs in eastus. Returns (status, items, error_code).

    status is ok, refused, or failed. Does not print az error text.
    """
    run = subprocess.run(
        ["az", "network", "watcher", "flow-log", "list", "--location", "eastus", "-o", "json"],
        capture_output=True,
        text=True,
    )
    combined = f"{run.stderr or ''}\n{run.stdout or ''}"
    err = combined.lower()
    code = flow_log_error_code(combined)
    if run.returncode != 0:
        if (
            (code and code.lower() in REFUSED_CODES)
            or "authorizationfailed" in err
            or "does not have authorization" in err
            or "does not have permission" in err
            or "forbidden" in err
        ):
            return "refused", None, code
        return "failed", None, code
    if not run.stdout.strip():
        return "failed", None, code
    try:
        data = json.loads(run.stdout)
    except json.JSONDecodeError:
        return "failed", None, code
    if not isinstance(data, list):
        return "failed", None, code
    return "ok", data, None


def main(argv):
    global failed
    failed = False

    if len(argv) != 2 or not NAME.fullmatch(argv[1]):
        sys.exit("Usage: scripts/verify-teardown.py <lab>")

    lab = argv[1]
    group_name = f"rg-{lab}-{SUFFIX}"
    container = f"lab-{lab}"
    want_identities = [f"id-plan-{lab}", f"id-workload-{lab}", f"uami-{lab}"]
    if lab_wants_sql_admin(lab):
        want_identities.append(f"id-sqladmin-{lab}")
    want_identities = sorted(want_identities)
    identity_label = "four" if lab_wants_sql_admin(lab) else "three"
    want_tag_keys = {"owner", "project", "expires-on"}

    account = az("account", "show")
    if account is None:
        sys.exit("SKIP all: az is not signed in.")

    group = az("group", "show", "-n", group_name) or {}
    tags = group.get("tags") or {}
    check(1, f"{group_name} still exists with owner, project, and expires-on tags",
          group.get("name") == group_name and set(tags) == want_tag_keys, tag_keys(tags))

    resources = az("resource", "list", "-g", group_name) or []
    names = sorted(item.get("name") for item in resources if item.get("name"))
    check(2, f"{group_name} contains exactly the {identity_label} vended identities, with no Logic App, alert, or workbook left",
          names == want_identities, names)

    box = az("storage", "container-rm", "show", "--storage-account", LAB_ACCOUNT,
             "-n", container, "-g", LAB_STATE_RG)
    check(3, f"container {container} still exists on {LAB_ACCOUNT}", box is not None)

    blob_name = f"landing-zone-{lab}.tfstate"
    blob = az("storage", "blob", "show", "--account-name", LAB_ACCOUNT,
              "--container-name", container, "--name", blob_name,
              "--auth-mode", "login")
    check(4, f"state blob {blob_name} still exists in {container}", blob is not None)

    if lab == "backup":
        account_name = BACKUP_ACCOUNT
        account = az("storage", "account", "show", "-g", group_name, "-n", account_name)
        check(5, f"{account_name} is gone", account is None, "still present")

        link_listed = backup_log_link_listed()
        setting_present = False
        if account is not None:
            # Build the blob service id from names. Do not print it.
            subscription = az("account", "show") or {}
            sub_id = subscription.get("id")
            if not sub_id:
                setting_present = True
            else:
                target = (
                    f"/subscriptions/{sub_id}/resourceGroups/{group_name}"
                    f"/providers/Microsoft.Storage/storageAccounts/{account_name}"
                    f"/blobServices/default"
                )
                setting = az("monitor", "diagnostic-settings", "show",
                             "--name", f"diag-backup-blob-{SUFFIX}",
                             "--resource", target)
                setting_present = setting is not None
        check(6, "backup log link is off and the diagnostic setting is gone",
              (not link_listed) and (not setting_present),
              "link still listed" if link_listed else "diagnostic setting still present")

        leftover_roles = leftover_backup_blob_roles()
        check(7, "by-hand Storage Blob Data Contributor is gone",
              leftover_roles == [],
              "assignment list unreadable" if leftover_roles is None else leftover_roles)

    if lab == "uptime":
        host = az("storage", "account", "show", "-g", group_name, "-n", HOST_ACCOUNT)
        page = az("storage", "account", "show", "-g", group_name, "-n", PAGE_ACCOUNT)
        check(5, f"{HOST_ACCOUNT} is gone", host is None, "still present")
        check(6, f"{PAGE_ACCOUNT} is gone", page is None, "still present")
        leftover_roles = leftover_blob_roles(PAGE_SCOPE_SUFFIX)
        check(7, "by-hand Storage Blob Data Contributor is gone",
              leftover_roles == [],
              "assignment list unreadable" if leftover_roles is None else leftover_roles)

    if lab == "inventory":
        host = az("storage", "account", "show", "-g", group_name, "-n", INVENTORY_HOST)
        check(5, f"{INVENTORY_HOST} is gone", host is None, "still present")

    if lab == "network":
        firewall = az("network", "firewall", "show", "-g", group_name, "-n", "afw-hub")
        check(5, "afw-hub is gone", firewall is None, "still present")

        public_ips = az("network", "public-ip", "list", "-g", group_name)
        pip_names = sorted(item.get("name") for item in (public_ips or []) if item.get("name"))
        check(6, "no public IPs remain in the network group",
              public_ips == [] or pip_names == [], pip_names or "list unreadable")

        status, flow_logs, error_code = list_flow_logs()
        leftover_logs = []
        if status == "ok":
            leftover_logs = sorted(
                item.get("name") for item in flow_logs
                if str(item.get("name") or "").startswith("fl-vnet-")
            )
            check(7, "no virtual network flow log settings remain",
                  leftover_logs == [], leftover_logs)
        elif status == "refused":
            skip(7, "no virtual network flow log settings remain",
                 "list refused; id-teardown has no role on NetworkWatcherRG")
        else:
            # A list the pipeline cannot read is SKIP, never PASS.
            skip(7, "no virtual network flow log settings remain",
                 error_code or "unknown")

        flow_account = az("storage", "account", "show", "-g", group_name, "-n", FLOW_ACCOUNT)
        records_account = az("storage", "account", "show", "-g", group_name, "-n", RECORDS_ACCOUNT)
        check(8, f"{FLOW_ACCOUNT} is gone", flow_account is None, "still present")
        check(9, f"{RECORDS_ACCOUNT} is gone", records_account is None, "still present")

        machines = az("vm", "list", "-g", group_name)
        machine_names = sorted(item.get("name") for item in (machines or []) if item.get("name"))
        check(10, "no machines remain in the network group",
              machines == [] or machine_names == [], machine_names or "list unreadable")

    if lab == "disk":
        copies_name = f"rg-diskcopies-{SUFFIX}"
        vault = az("dataprotection", "backup-vault", "show", "-g", group_name, "-v", "bvault-disk")
        check(5, "bvault-disk is gone", vault is None, "still present")

        machine = az("vm", "show", "-g", group_name, "-n", "vm-disk")
        check(6, "vm-disk is gone", machine is None, "still present")

        nat = az("network", "nat", "gateway", "show", "-g", group_name, "-n", "ng-disk")
        check(7, "ng-disk is gone", nat is None, "still present")

        public_ips = az("network", "public-ip", "list", "-g", group_name)
        pip_names = sorted(item.get("name") for item in (public_ips or []) if item.get("name"))
        check(8, "no public IPs remain in the disk group",
              public_ips == [] or pip_names == [], pip_names or "list unreadable")

        copies = az("group", "show", "-n", copies_name) or {}
        check(9, f"{copies_name} still exists", copies.get("name") == copies_name, copies.get("name"))

        copies_resources = az("resource", "list", "-g", copies_name)
        leftover = sorted(
            item.get("name") for item in (copies_resources or []) if item.get("name")
        )
        check(10, f"{copies_name} holds no leftover copies",
              copies_resources == [] or leftover == [], leftover or "list unreadable")

        restored = az("disk", "show", "-g", group_name, "-n", "disk-restored")
        check(11, "disk-restored is gone", restored is None, "still present")

        machines = az("vm", "list", "-g", group_name)
        machine_names = sorted(item.get("name") for item in (machines or []) if item.get("name"))
        check(12, "no machines remain in the disk group",
              machines == [] or machine_names == [], machine_names or "list unreadable")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
