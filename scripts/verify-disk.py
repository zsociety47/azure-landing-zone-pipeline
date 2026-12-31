#!/usr/bin/env python3
"""Reads the live disk root after apply and prints PASS or FAIL.

Needs: az signed in. Output: numbered lines. Exit 0 if all pass, 1 otherwise.
Side effects: none. Does not call Run Command. Does not print addresses,
account ids, or keys. Default expects the backup instance off.
Set BACKUP_INSTANCE_ENABLED=true after a later apply that turns it on.
"""
import json
import os
import subprocess
import sys

SUFFIX = "zeon01"
GROUP = f"rg-disk-{SUFFIX}"
COPIES = f"rg-diskcopies-{SUFFIX}"
VAULT = "bvault-disk"
POLICY = "policy-disk-hourly"
INSTANCE = "backup-disk-data"
ALERT = "alert-disk-backup-failed"
BACKUP_INSTANCE_ENABLED = os.environ.get("BACKUP_INSTANCE_ENABLED", "false").lower() == "true"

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


def prefixes(resource):
    space = (resource or {}).get("addressSpace") or {}
    return space.get("addressPrefixes") or (resource or {}).get("addressPrefixes") or []


def nsg_rules(name):
    group = az("network", "nsg", "show", "-g", GROUP, "-n", name) or {}
    return group.get("securityRules") or []


def has_rule(rules, direction, access, dest, port="443"):
    for rule in rules:
        dests = rule.get("destinationAddressPrefix") or ""
        dest_list = rule.get("destinationAddressPrefixes") or []
        ports = rule.get("destinationPortRange") or ""
        port_list = rule.get("destinationPortRanges") or []
        if (
            rule.get("direction") == direction
            and rule.get("access") == access
            and (rule.get("protocol") in ("Tcp", "TCP", "*") or dest == "*")
            and (dest == dests or dest in dest_list)
            and (port == ports or port in port_list or ports == "*" or dest == "*")
        ):
            return True
    return False


def inbound_allows(rules):
    return [
        rule.get("name")
        for rule in rules
        if rule.get("direction") == "Inbound" and rule.get("access") == "Allow"
    ]


def policy_repeating_intervals(policy):
    """Hourly intervals from the live policy shape.

    Azure returns properties.policyRules[].trigger.schedule.repeatingTimeIntervals.
    """
    intervals = []
    policy_props = (policy or {}).get("properties") or (policy or {})
    for rule in policy_props.get("policyRules") or []:
        trigger = rule.get("trigger") or {}
        schedule = trigger.get("schedule") or {}
        intervals.extend(schedule.get("repeatingTimeIntervals") or [])
    return intervals


def policy_repeats_hourly(policy):
    intervals = policy_repeating_intervals(policy)
    hourly = any(item.endswith("/PT1H") or item.endswith("PT1H") for item in intervals)
    return hourly, intervals


def nic_has_public_ip(nic_name):
    nic = az("network", "nic", "show", "-g", GROUP, "-n", nic_name) or {}
    for config in nic.get("ipConfigurations") or []:
        if config.get("publicIPAddress") or config.get("publicIpAddress"):
            return True
    return False


def main():
    global failed
    failed = False
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    group = az("group", "show", "-n", GROUP) or {}
    check(1, f"{GROUP} exists", group.get("name") == GROUP, group.get("name"))

    copies = az("group", "show", "-n", COPIES) or {}
    check(2, f"{COPIES} exists", copies.get("name") == COPIES, copies.get("name"))

    vnet = az("network", "vnet", "show", "-g", GROUP, "-n", "vnet-disk") or {}
    check(3, "vnet-disk is 10.90.0.0/24", prefixes(vnet) == ["10.90.0.0/24"], prefixes(vnet))

    subnet = az("network", "vnet", "subnet", "show", "-g", GROUP, "--vnet-name", "vnet-disk", "-n", "snet-disk") or {}
    check(4, "snet-disk default outbound access is off",
          subnet.get("defaultOutboundAccess") is False, subnet.get("defaultOutboundAccess"))
    nat = (subnet.get("natGateway") or {}).get("id") or ""
    check(5, "snet-disk uses ng-disk", nat.lower().endswith("/natgateways/ng-disk"), "missing")

    check(6, "vm-disk has no public IP", not nic_has_public_ip("nic-disk"), "public IP present")

    machine = az("vm", "show", "-g", GROUP, "-n", "vm-disk") or {}
    size = ((machine.get("hardwareProfile") or {}).get("vmSize"))
    check(7, "vm-disk is Standard_D2als_v6", size == "Standard_D2als_v6", size)

    disk = az("disk", "show", "-g", GROUP, "-n", "disk-data") or {}
    attached = (disk.get("managedBy") or "").lower().endswith("/virtualmachines/vm-disk")
    check(8, "disk-data is attached to vm-disk", attached, disk.get("name") or "missing")

    rules = nsg_rules("nsg-disk")
    check(9, "nsg-disk allows outbound TCP 443 to AzureCloud",
          has_rule(rules, "Outbound", "Allow", "AzureCloud"), "missing")
    check(10, "nsg-disk denies other outbound traffic",
          has_rule(rules, "Outbound", "Deny", "*", port="*"), "missing")
    check(11, "nsg-disk has no inbound allow", inbound_allows(rules) == [], inbound_allows(rules))

    vault = az("dataprotection", "backup-vault", "show", "-g", GROUP, "-v", VAULT) or {}
    props = vault.get("properties") or vault
    storage = ((props.get("storageSettings") or [{}])[0]) if isinstance(props.get("storageSettings"), list) else {}
    redundancy = storage.get("datastoreType") or storage.get("type") or props.get("redundancy")
    check(12, f"{VAULT} exists", vault.get("name") == VAULT, vault.get("name"))
    identity_type = ((vault.get("identity") or {}).get("type") or "")
    check(13, f"{VAULT} has a system-assigned identity",
          "SystemAssigned" in identity_type, identity_type or "missing")
    soft = ((props.get("securitySettings") or {}).get("softDeleteSettings") or {}).get("state")
    check(14, f"{VAULT} soft delete is off", soft in ("Off", "off"), soft)
    immutable = ((props.get("securitySettings") or {}).get("immutabilitySettings") or {}).get("state")
    check(15, f"{VAULT} immutability is off", immutable in ("Disabled", "disabled", None) and vault.get("name") == VAULT,
          immutable)

    policy = az("dataprotection", "backup-policy", "show", "-g", GROUP, "-v", VAULT, "-n", POLICY) or {}
    hourly, intervals = policy_repeats_hourly(policy)
    check(16, f"{POLICY} repeats every hour", hourly, intervals or policy.get("name") or "missing")

    instances = az("dataprotection", "backup-instance", "list", "-g", GROUP, "-v", VAULT)
    names = sorted(item.get("name") for item in (instances or []) if item.get("name"))
    if BACKUP_INSTANCE_ENABLED:
        check(17, f"{INSTANCE} is present", INSTANCE in names, names)
    else:
        check(17, "no backup instance is present", instances == [] or names == [], names or "list unreadable")

    alert = az("monitor", "metrics", "alert", "show", "-g", GROUP, "-n", ALERT) or {}
    check(18, f"{ALERT} exists", alert.get("name") == ALERT, alert.get("name"))

    copies_disks = az("disk", "list", "-g", COPIES)
    copies_snaps = az("snapshot", "list", "-g", COPIES)
    leftover = []
    if isinstance(copies_disks, list):
        leftover.extend(item.get("name") for item in copies_disks if item.get("name"))
    if isinstance(copies_snaps, list):
        leftover.extend(item.get("name") for item in copies_snaps if item.get("name"))
    if BACKUP_INSTANCE_ENABLED:
        check(19, f"{COPIES} holds backup copies", leftover != [], leftover or "none")
    else:
        check(19, f"{COPIES} holds no disk copies yet", leftover == [], leftover or "list unreadable")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
