#!/usr/bin/env python3
"""Reads the live Azure side of one lab after teardown and prints PASS or FAIL.

Needs: az signed in to the right subscription (az login).
Output: numbered lines. Exit 0 if every check passes, 1 otherwise.
Side effects: none. Does not print subscription, tenant, client or principal ids.
On a failed tag check, prints tag keys only. Does not print az error text.
"""
import json
import re
import subprocess
import sys

SUFFIX = "zeon01"
LAB_STATE_RG = f"rg-labstate-{SUFFIX}"
LAB_ACCOUNT = f"stlabstate{SUFFIX}"
NAME = re.compile(r"^[a-z0-9]{3,12}$")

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


def tag_keys(tags):
    """Public logs may show tag keys. Tag values stay out."""
    if not isinstance(tags, dict) or not tags:
        return []
    return sorted(tags)


def check(number, label, ok, found="nothing or not as declared"):
    global failed
    print(f"{number:02d}  {label}: " + ("PASS" if ok else f"FAIL (found {found})"))
    failed = failed or not ok


def main(argv):
    global failed
    failed = False

    if len(argv) != 2 or not NAME.fullmatch(argv[1]):
        sys.exit("Usage: scripts/verify-teardown.py <lab>")

    lab = argv[1]
    group_name = f"rg-{lab}-{SUFFIX}"
    container = f"lab-{lab}"
    want_identities = sorted([f"id-plan-{lab}", f"id-workload-{lab}", f"uami-{lab}"])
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
    check(2, f"{group_name} contains exactly the three vended identities, with no Logic App, alert, or workbook left",
          names == want_identities, names)

    box = az("storage", "container-rm", "show", "--storage-account", LAB_ACCOUNT,
             "-n", container, "-g", LAB_STATE_RG)
    check(3, f"container {container} still exists on {LAB_ACCOUNT}", box is not None)

    blob_name = f"landing-zone-{lab}.tfstate"
    blob = az("storage", "blob", "show", "--account-name", LAB_ACCOUNT,
              "--container-name", container, "--name", blob_name,
              "--auth-mode", "login")
    check(4, f"state blob {blob_name} still exists in {container}", blob is not None)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
