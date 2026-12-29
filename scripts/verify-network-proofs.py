#!/usr/bin/env python3
"""Runs the three network proofs while the firewall is on.

Needs: az signed in, with the log-analytics extension. Output: numbered
lines. Exit 0 if all pass, 1 otherwise. If the firewall is off, every
proof prints SKIP with that reason, not PASS. A missing log row is FAIL.
Does not print private or public addresses, account ids, or keys.
Side effects: Run Command sends test traffic from vm-records, only while
the firewall is on. No Azure setting is changed.
A company would use Bastion with session recording in place of Run Command.
The AzureCloud network allow runs before application rules, so an
Azure-hosted site bypasses the site filter. A company would not allow
the whole AzureCloud tag, or would put the site filter first.
"""
import datetime
import ipaddress
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

SUFFIX = "zeon01"
GROUP = f"rg-network-{SUFFIX}"
FIREWALL = "afw-hub"
FIREWALL_TYPE = "microsoft.network/azurefirewalls"
WORKSPACE = f"log-platform-{SUFFIX}"
PLATFORM_GROUP = f"rg-platform-{SUFFIX}"
RECORDS_STORE = f"strecords{SUFFIX}"
STORE_HOST = f"{RECORDS_STORE}.blob.core.windows.net"
STORE_SUBNET = ipaddress.ip_network("10.80.1.64/26")
ALLOWED_SITE = "www.microsoft.com"
DENIED_SITE = "example.com"
LOG_WAIT_SECONDS = 600
LOG_POLL_SECONDS = 30
# curl exits that mean the connection was cut or dropped: 7 refused,
# 28 timed out, 35 TLS handshake cut, 52 empty reply, 55 and 56 reset.
# 6 (name not resolved) is left out: that is not the firewall.
BLOCKED_CURL_EXITS = {7, 28, 35, 52, 55, 56}
LABELS = {
    1: "records cannot reach reporting, and a deny row exists",
    2: "example.com fails and a deny row exists; microsoft.com succeeds",
    3: "records store is closed to the internet and reachable privately",
}

failed = False


def az(*args):
    run = subprocess.run(["az", *args, "-o", "json"], capture_output=True, text=True)
    if run.returncode != 0 or not run.stdout.strip():
        return None
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        return None


def check(number, problem):
    """An empty problem string is a pass."""
    global failed
    print(f"{number:02d}  {LABELS[number]}: " + (f"FAIL (found {problem})" if problem else "PASS"))
    failed = failed or bool(problem)


def firewall_present():
    """True, False, or None when the resource list cannot be read."""
    resources = az("resource", "list", "-g", GROUP)
    if not isinstance(resources, list):
        return None
    return any(item.get("name") == FIREWALL and str(item.get("type")).lower() == FIREWALL_TYPE
               for item in resources)


def parse_ip(text):
    try:
        return ipaddress.IPv4Address(text)
    except (ipaddress.AddressValueError, ValueError, TypeError):
        return None


def nic_private_ip(nic_name):
    nic = az("network", "nic", "show", "-g", GROUP, "-n", nic_name) or {}
    configs = nic.get("ipConfigurations") or []
    if not configs:
        return None
    return parse_ip(configs[0].get("privateIPAddress") or configs[0].get("privateIpAddress"))


def run_command(script):
    """Standard output of one guest script. Empty when the call fails."""
    result = az("vm", "run-command", "invoke", "-g", GROUP, "-n", "vm-records",
                "--command-id", "RunShellScript", "--scripts", script)
    if not isinstance(result, dict):
        return ""
    text = "\n".join(item.get("message") or "" for item in result.get("value") or [])
    if "[stdout]" in text:
        text = text.split("[stdout]", 1)[1].split("[stderr]", 1)[0]
    return text


def labelled(text, label):
    """Value of the one line LABEL=value. None if missing or repeated."""
    values = re.findall(rf"^{label}=([A-Za-z0-9.,]*)$", text, re.MULTILINE)
    return values[0] if len(values) == 1 else None


def guest_python(body):
    return "python3 - <<'PY'\nimport socket, sys\n" + body + "\nPY\n"


def peer_script(address):
    return guest_python(f"""try:
    socket.create_connection(("{address}", 443), timeout=5).close()
    print("PEER=OPEN")
except (socket.timeout, ConnectionError):
    print("PEER=CLOSED")
except OSError:
    print("PEER=ERROR")""")


def sites_script():
    probe = "code=$(curl -s -o /dev/null -w '%{{http_code}}' --max-time 15 https://{site}); rc=$?; echo {label}=$code; echo {label}EXIT=$rc\n"
    return probe.format(site=ALLOWED_SITE, label="MS") + probe.format(site=DENIED_SITE, label="EX")


def store_script():
    return guest_python(f"""try:
    found = sorted({{info[4][0] for info in socket.getaddrinfo("{STORE_HOST}", 443, socket.AF_INET)}})
except OSError:
    print("STOREIP=")
    sys.exit(0)
print("STOREIP=" + ",".join(found))
try:
    for address in found:
        socket.create_connection((address, 443), timeout=5).close()
    print("STORE=OPEN")
except OSError:
    print("STORE=CLOSED")""")


def peer_problem(text):
    result = labelled(text, "PEER")
    if result == "CLOSED":
        return ""
    if result == "OPEN":
        return "connection open"
    return "no usable Run Command result"


def number(text, label):
    value = labelled(text, label)
    return int(value) if value and value.isdigit() else None


def sites_problem(text):
    ms, ms_exit, ex, ex_exit = (number(text, label) for label in ("MS", "MSEXIT", "EX", "EXEXIT"))
    if None in (ms, ms_exit, ex, ex_exit):
        return "no usable Run Command result"
    if ms_exit != 0 or not 200 <= ms < 400:
        return f"{ALLOWED_SITE} status {ms}, curl exit {ms_exit}"
    if (ex_exit in BLOCKED_CURL_EXITS and ex == 0) or (ex_exit == 0 and ex == 403):
        return ""
    return f"{DENIED_SITE} status {ex}, curl exit {ex_exit}"


def public_status():
    url = f"https://{STORE_HOST}/files?restype=container&comp=list"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            return response.status
    except urllib.error.HTTPError as error:
        error.close()
        return error.code
    except (urllib.error.URLError, OSError):
        return None


def public_problem():
    account = az("storage", "account", "show", "-g", GROUP, "-n", RECORDS_STORE) or {}
    access = account.get("publicNetworkAccess")
    if access != "Disabled":
        return f"public network access {access or 'unreadable'}"
    status = public_status()
    if status != 403:
        return f"public request status {status or 'unreachable'}"
    return ""


def private_problem(text):
    resolved = labelled(text, "STOREIP")
    if resolved is None:
        return "no usable Run Command result"
    addresses = [parse_ip(part) for part in resolved.split(",")]
    if None in addresses:
        return "store name did not resolve"
    if any(address not in STORE_SUBNET for address in addresses):
        return "store name resolved outside the private endpoint subnet"
    if labelled(text, "STORE") != "OPEN":
        return "no TCP 443 connection to the private endpoint"
    return ""


def parse_time(text):
    # Azure prints seven fractional digits. Keep six.
    match = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(?:Z|\+00:00)$", str(text))
    if not match:
        return None
    micro = (match.group(2) or "0")[:6].ljust(6, "0")
    return datetime.datetime.fromisoformat(f"{match.group(1)}.{micro}+00:00")


def new_rows(rows, started):
    """Count rows generated after this run started. None if the query failed."""
    if not isinstance(rows, list):
        return None
    times = [parse_time(row.get("TimeGenerated")) for row in rows if isinstance(row, dict)]
    return sum(1 for moment in times if moment is not None and moment > started)


def log_queries(started, records_ip, reporting_ip):
    since = f"| where TimeGenerated > datetime({started.strftime('%Y-%m-%dT%H:%M:%S.%fZ')}) "
    deny = "| where Action has 'Deny' or ActionReason has 'Default Action' | project TimeGenerated"
    return {
        1: f"AZFWNetworkRule {since}| where SourceIp == '{records_ip}' and DestinationIp == '{reporting_ip}' "
           f"| where DestinationPort == 443 {deny}",
        2: f"AZFWApplicationRule {since}| where SourceIp == '{records_ip}' "
           f"| where Fqdn has '{DENIED_SITE}' {deny}",
    }


def wait_for_logs(queries, started):
    """Retry every pending query until it has a new row or 10 minutes pass."""
    workspace = az("monitor", "log-analytics", "workspace", "show",
                   "-g", PLATFORM_GROUP, "-n", WORKSPACE) or {}
    customer = workspace.get("customerId")
    if not customer:
        return {key: "log workspace unreadable" for key in queries}
    deadline = time.monotonic() + LOG_WAIT_SECONDS
    pending, problems = dict(queries), {}
    while True:
        for key, query in list(pending.items()):
            count = new_rows(az("monitor", "log-analytics", "query", "-w", customer,
                                "--analytics-query", query, "--timespan", "PT1H"), started)
            problems[key] = "" if count else ("log query failed" if count is None else "no new deny row")
            if count:
                del pending[key]
        remaining = deadline - time.monotonic()
        if not pending or remaining <= 0:
            return problems
        time.sleep(min(LOG_POLL_SECONDS, remaining))


def main():
    global failed
    failed = False
    started = datetime.datetime.now(datetime.timezone.utc)
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    present = firewall_present()
    if present is False:
        for key, label in LABELS.items():
            print(f"{key:02d}  {label}: SKIP (firewall is off)")
        return 0
    records_ip = nic_private_ip("nic-records") if present else None
    reporting_ip = nic_private_ip("nic-reporting") if present else None
    if not records_ip or not reporting_ip:
        reason = "resource list unreadable" if present is None else "machine address unreadable"
        for key in LABELS:
            check(key, reason)
        return 1

    problems = {
        1: peer_problem(run_command(peer_script(reporting_ip))),
        2: sites_problem(run_command(sites_script())),
        3: public_problem() or private_problem(run_command(store_script())),
    }
    queries = {key: query for key, query in log_queries(started, records_ip, reporting_ip).items()
               if not problems[key]}
    if queries:
        problems.update(wait_for_logs(queries, started))
    for key in LABELS:
        check(key, problems[key])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
