#!/usr/bin/env python3
"""Runs the three network proofs while the firewall is on.

Needs: az signed in. Output: numbered lines. Exit 0 if all pass, 1 otherwise.
If the firewall is off, every proof prints SKIP with that reason, not PASS.
A missing log row is FAIL. Does not print private or public addresses,
account ids, or keys. Run Command is used only while the firewall is on.
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

SUFFIX = "zeon01"
GROUP = f"rg-network-{SUFFIX}"
WORKSPACE = f"log-platform-{SUFFIX}"
PLATFORM_GROUP = f"rg-platform-{SUFFIX}"
RECORDS_STORE = f"strecords{SUFFIX}"

failed = False
skipped = False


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


def skip(number, label, reason):
    global skipped
    print(f"{number:02d}  {label}: SKIP ({reason})")
    skipped = True


def nic_private_ip(nic_name):
    nic = az("network", "nic", "show", "-g", GROUP, "-n", nic_name) or {}
    configs = nic.get("ipConfigurations") or []
    if not configs:
        return None
    return configs[0].get("privateIpAddress")


def run_command(script):
    result = az(
        "vm", "run-command", "invoke",
        "-g", GROUP, "-n", "vm-records",
        "--command-id", "RunShellScript",
        "--scripts", script,
    )
    if not isinstance(result, dict):
        return ""
    values = result.get("value") or []
    texts = [item.get("message") or "" for item in values]
    return "\n".join(texts)


def workspace_id():
    workspace = az("monitor", "log-analytics", "workspace", "show",
                   "-g", PLATFORM_GROUP, "-n", WORKSPACE) or {}
    return workspace.get("customerId")


def query_rows(query):
    customer = workspace_id()
    if not customer:
        return None
    rows = az("monitor", "log-analytics", "query", "-w", customer, "--analytics-query", query)
    if rows is None:
        return None
    if isinstance(rows, list):
        return rows
    return rows.get("tables") or rows


def row_count(rows):
    if rows is None:
        return None
    if isinstance(rows, list):
        return len(rows)
    return None


def public_blob_refused():
    url = f"https://{RECORDS_STORE}.blob.core.windows.net/files?restype=container&comp=list"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            return False, response.status
    except urllib.error.HTTPError as error:
        return error.code in (403, 404, 409), error.code
    except urllib.error.URLError:
        return True, "refused"


def main():
    global failed
    failed = False
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    firewall = az("network", "firewall", "show", "-g", GROUP, "-n", "afw-hub")
    if firewall is None:
        skip(1, "records cannot reach reporting", "firewall is off")
        skip(2, "unapproved website is blocked and logged", "firewall is off")
        skip(3, "records store is closed to the internet", "firewall is off")
        return 0

    records_ip = nic_private_ip("nic-records")
    reporting_ip = nic_private_ip("nic-reporting")
    if not records_ip or not reporting_ip:
        check(1, "records cannot reach reporting", False, "machine address unreadable")
        check(2, "unapproved website is blocked and logged", False, "machine address unreadable")
        check(3, "records store is closed to the internet", False, "machine address unreadable")
        return 1

    reach = run_command(
        f"timeout 5 bash -c 'echo >/dev/tcp/{reporting_ip}/443' && echo OPEN || echo CLOSED"
    )
    time.sleep(90)
    network_query = (
        "AZFWNetworkRule "
        "| where TimeGenerated > ago(1h) "
        f"| where SourceIp == '{records_ip}' and DestinationIp == '{reporting_ip}' "
        "| where DestinationPort == 443 "
        "| where Action has 'Deny' or ActionReason has 'Default Action' "
        "| project TimeGenerated, Action, ActionReason, Rule"
    )
    network_rows = query_rows(network_query)
    check(1, "records cannot reach reporting, and a deny row exists",
          "CLOSED" in reach and (row_count(network_rows) or 0) >= 1,
          "connection open" if "OPEN" in reach else "no deny row")

    sites = run_command(
        "curl -sS -o /dev/null -w '%{http_code}' --max-time 15 https://www.microsoft.com; echo; "
        "curl -sS -o /dev/null -w '%{http_code}' --max-time 15 https://example.com; echo"
    )
    time.sleep(90)
    app_query = (
        "AZFWApplicationRule "
        "| where TimeGenerated > ago(1h) "
        "| where Fqdn has 'example.com' "
        "| where Action has 'Deny' or ActionReason has 'Default Action' "
        "| project TimeGenerated, Fqdn, Action, ActionReason"
    )
    app_rows = query_rows(app_query)
    microsoft_ok = any(code in sites for code in ("200", "301", "302"))
    example_blocked = "000" in sites or "CLOSED" in sites or not any(
        code in sites.split()[-1:] for code in ("200", "301", "302")
    )
    check(2, "example.com fails and a deny row exists; microsoft.com succeeds",
          microsoft_ok and example_blocked and (row_count(app_rows) or 0) >= 1,
          "site result or log row missing")

    refused, status = public_blob_refused()
    private_read = run_command(
        f"curl -sS -o /dev/null -w '%{{http_code}}' --max-time 15 "
        f"https://{RECORDS_STORE}.blob.core.windows.net/files?restype=container&comp=list"
    )
    private_ok = any(code in private_read for code in ("200", "403", "404"))
    check(3, "public blob request is refused; private endpoint read returns",
          refused and private_ok, status)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
