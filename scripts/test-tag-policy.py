#!/usr/bin/env python3
"""Hand-run proof for the lab-group tag rule. Not for pull request checks.

Run it yourself, from a terminal. It asks for a typed yes, then creates and
deletes one empty resource group. It refuses to start if that group exists,
and it deletes only a group this run created.

  python3 scripts/test-tag-policy.py --expect audit
  python3 scripts/test-tag-policy.py --expect deny

--expect audit
  Creates untagged rg-policytest-zeon01, starts one compliance scan, and waits
  until that group is non-compliant on audit-lab-tags-zeon01. rg-staticweb-poc-zeon01
  must not be non-compliant on that same assignment.

--expect deny
  An untagged create must be refused by audit-lab-tags-zeon01, not by some other
  error. The same name with owner, project and expires-on set must succeed.

Other Audit findings, confirmed by hand (this script does not create them):

- Find the storage account whose resource group name starts with
  cloud-shell-storage. It is in South Central US. It should be non-compliant
  for allowed locations and for storage public network access. That is the
  proof the audits are running.
- ststaticwebpoczeon01 should not be non-compliant for storage public network
  access. Its account is excluded. Its group is not the exclusion.

Do not print resource ids. Lines from Azure that would show one are redacted.
"""
import json
import re
import signal
import subprocess
import sys
import time

SUFFIX = "zeon01"
GROUP = f"rg-policytest-{SUFFIX}"
STATIC_GROUP = f"rg-staticweb-poc-{SUFFIX}"
ASSIGNMENT = f"audit-lab-tags-{SUFFIX}"
TAGS = (
    "owner=zeon",
    "project=azure-landing-zone-pipeline",
    "expires-on=2026-12-31",
)
TIMEOUT_SECONDS = 15 * 60
POLL_SECONDS = 30
SCAN_URL = (
    "https://management.azure.com/subscriptions/{subscriptionId}"
    "/providers/Microsoft.PolicyInsights/policyStates/latest/triggerEvaluation"
    "?api-version=2019-10-01"
)
QUERY_URL = (
    "https://management.azure.com/subscriptions/{subscriptionId}"
    "/providers/Microsoft.PolicyInsights/policyStates/latest/queryResults"
    "?api-version=2019-10-01"
)
GUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
SUBSCRIPTION = re.compile(r"/subscriptions/[^/\s\"']+")
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def redact(text):
    text = SUBSCRIPTION.sub("/subscriptions/[redacted]", text or "")
    text = GUID.sub("[redacted]", text)
    return EMAIL.sub("[redacted]", text)


def run(args):
    return subprocess.run(["az", *args], capture_output=True, text=True)


def group_exists():
    """True, False, or None when the check itself failed."""
    result = run(["group", "exists", "--name", GROUP, "-o", "tsv"])
    if result.returncode != 0:
        return None
    answer = result.stdout.strip().lower()
    if answer == "true":
        return True
    if answer == "false":
        return False
    return None


def resource_name(resource_id):
    if not isinstance(resource_id, str) or "/" not in resource_id:
        return ""
    return resource_id.rstrip("/").rsplit("/", 1)[-1]


def create_group(tags):
    command = ["group", "create", "--name", GROUP, "--location", "eastus", "-o", "none"]
    if tags:
        command.append("--tags")
        command.extend(tags)
    result = run(command)
    result.text = (result.stdout or "") + (result.stderr or "")
    result.ok = result.returncode == 0
    return result


def start_scan():
    result = run(["rest", "--method", "post", "--url", SCAN_URL])
    if result.returncode == 0:
        return True
    print("Could not start the policy compliance scan.")
    detail = redact(result.stderr or result.stdout).strip()
    if detail:
        print(detail[-400:])
    return False


def noncompliant(group):
    body = json.dumps({"filter": f"PolicyAssignmentName eq '{ASSIGNMENT}'"})
    result = run([
        "rest", "--method", "post", "--url", QUERY_URL,
        "--body", body, "--headers", "Content-Type=application/json", "-o", "json",
    ])
    if result.returncode != 0 or not result.stdout.strip():
        return False
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return False
    rows = data.get("value") if isinstance(data, dict) else data
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        # The query returns every assignment, so match this one by name.
        if (row.get("policyAssignmentName") or "").lower() != ASSIGNMENT:
            continue
        state = row.get("complianceState") or ""
        if state == "NonCompliant" and resource_name(row.get("resourceId") or "") == group:
            return True
    return False


def wait_for_noncompliant():
    deadline = time.time() + TIMEOUT_SECONDS
    while time.time() < deadline:
        if noncompliant(GROUP):
            return True
        left = int((deadline - time.time()) // 60)
        print(f"Waiting for Azure to evaluate {GROUP} (up to {left} more minutes) ...", flush=True)
        time.sleep(POLL_SECONDS)
    return False


def delete_group():
    result = run(["group", "delete", "--name", GROUP, "--yes"])
    if result.returncode == 0:
        return True
    print(f"CLEANUP FAILED. {GROUP} may still exist. Delete that group by hand.", file=sys.stderr)
    detail = redact(result.stderr or result.stdout).strip()
    if detail:
        print(detail[-400:], file=sys.stderr)
    return False


def audit():
    created = create_group(())
    if not created.ok:
        print(f"Could not create untagged {GROUP}.")
        print(redact(created.text).strip()[-400:])
        return 1, group_exists() is True
    if not start_scan():
        return 1, True
    if not wait_for_noncompliant():
        minutes = TIMEOUT_SECONDS // 60
        print(f"Timed out after {minutes} minutes waiting for {GROUP} "
              f"to be non-compliant on {ASSIGNMENT}.")
        return 1, True
    if noncompliant(STATIC_GROUP):
        print(f"{STATIC_GROUP} is non-compliant on {ASSIGNMENT}. It must not be.")
        return 1, True
    print(f"PASS  {GROUP} is non-compliant on {ASSIGNMENT}, and {STATIC_GROUP} is not.")
    return 0, True


def deny():
    untagged = create_group(())
    created = untagged.ok or group_exists() is True
    if untagged.ok:
        print(f"Untagged create of {GROUP} was allowed. {ASSIGNMENT} did not refuse it.")
        return 1, True
    if ASSIGNMENT not in untagged.text:
        print(f"Untagged create failed, but not because of {ASSIGNMENT}.")
        print(redact(untagged.text).strip()[-400:])
        return 1, created
    tagged = create_group(TAGS)
    created = created or tagged.ok or group_exists() is True
    if not tagged.ok:
        print(f"Tagged create of {GROUP} failed.")
        print(redact(tagged.text).strip()[-400:])
        return 1, created
    print(f"PASS  untagged create was refused by {ASSIGNMENT}, and the tagged create was allowed.")
    return 0, True


def main():
    expect = None
    if len(sys.argv) == 3 and sys.argv[1] == "--expect" and sys.argv[2] in ("audit", "deny"):
        expect = sys.argv[2]
    if expect is None:
        sys.exit("Use --expect audit or --expect deny. Nothing was created.")
    if not sys.stdin.isatty():
        sys.exit("Refusing to run without a terminal. This script is not for the pull request checks.")
    exists = group_exists()
    if exists is None:
        sys.exit(f"Could not check whether {GROUP} exists. Nothing was created.")
    if exists:
        sys.exit(f"Refusing to start. {GROUP} already exists. Nothing was created.")
    answer = input(f"Type yes to create and then delete {GROUP}: ")
    if answer != "yes":
        sys.exit("Stopped. Nothing was created.")
    exists = group_exists()
    if exists is None:
        sys.exit(f"Could not check whether {GROUP} exists. Nothing was created.")
    if exists:
        sys.exit(f"Refusing to start. {GROUP} already exists. Nothing was created.")

    code = 1
    try:
        code, _ = audit() if expect == "audit" else deny()
    except KeyboardInterrupt:
        print("\nCancelled. Cleaning up before exiting.")
        code = 130
    finally:
        # The group did not exist when this run started, so if it exists now
        # this run created it, even if we were interrupted mid-step.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        left_behind = group_exists()
        if left_behind is None:
            print(f"CLEANUP UNKNOWN. Could not check for {GROUP}. Look for it and delete it by hand.",
                  file=sys.stderr)
            code = 1
        elif left_behind:
            print(f"Deleting {GROUP}. This takes a moment, leave it running.", flush=True)
            if not delete_group():
                code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
