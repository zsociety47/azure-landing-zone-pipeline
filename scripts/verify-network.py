#!/usr/bin/env python3
"""Reads the live network root after apply and prints PASS or FAIL.

Needs: az signed in. Output: numbered lines. Exit 0 if all pass, 1 otherwise.
Side effects: none. Does not call Run Command. Does not print addresses,
account ids, or keys. Set FIREWALL_ENABLED=true after a proof-session apply.
Default is false, matching the first apply.
"""
import json
import os
import subprocess
import sys

SUFFIX = "zeon01"
GROUP = f"rg-network-{SUFFIX}"
RECORDS_STORE = f"strecords{SUFFIX}"
FLOW_STORE = f"stflow{SUFFIX}"
RECORDS_WING = "10.80.1.0/24"
REPORTING_WING = "10.80.2.0/24"
RECORDS_WORKLOAD = "10.80.1.0/26"
RECORDS_STORE_SUBNET = "10.80.1.64/26"
FIREWALL_ENABLED = os.environ.get("FIREWALL_ENABLED", "false").lower() == "true"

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


def subnet_outbound_off(vnet, subnet):
    item = az("network", "vnet", "subnet", "show", "-g", GROUP, "--vnet-name", vnet, "-n", subnet) or {}
    return item.get("defaultOutboundAccess") is False, item.get("defaultOutboundAccess")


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
            and (rule.get("protocol") in ("Tcp", "TCP", "*"))
            and (dest == dests or dest in dest_list)
            and (port == ports or port in port_list or ports == "*")
        ):
            return True
    return False


def inbound_allows(rules):
    return [
        rule.get("name")
        for rule in rules
        if rule.get("direction") == "Inbound" and rule.get("access") == "Allow"
    ]


def inbound_deny_priority(rules, source):
    """Priority of an inbound rule that denies all traffic from source, or None."""
    for rule in rules:
        sources = [rule.get("sourceAddressPrefix")] + (rule.get("sourceAddressPrefixes") or [])
        if (
            rule.get("direction") == "Inbound"
            and rule.get("access") == "Deny"
            and source in sources
            and rule.get("protocol") == "*"
            and rule.get("destinationPortRange") == "*"
            and rule.get("destinationAddressPrefix") == "*"
            and isinstance(rule.get("priority"), int)
        ):
            return rule["priority"]
    return None


def store_inbound_ok(rules):
    """Only the records allow, then a Deny for the rest of VirtualNetwork."""
    deny = inbound_deny_priority(rules, "VirtualNetwork")
    allows = [rule for rule in rules
              if rule.get("direction") == "Inbound" and rule.get("access") == "Allow"]
    if deny is None or len(allows) != 1:
        return False
    allow = allows[0]
    return (
        allow.get("sourceAddressPrefix") == RECORDS_WORKLOAD
        and has_rule([allow], "Inbound", "Allow", RECORDS_STORE_SUBNET)
        and isinstance(allow.get("priority"), int)
        and allow["priority"] < deny
    )


def nic_has_public_ip(nic_name):
    nic = az("network", "nic", "show", "-g", GROUP, "-n", nic_name) or {}
    for config in nic.get("ipConfigurations") or []:
        if config.get("publicIPAddress") or config.get("publicIpAddress"):
            return True
    return False


def route_prefixes(table):
    routes = az("network", "route-table", "route", "list", "-g", GROUP, "--route-table-name", table)
    if not isinstance(routes, list):
        return None
    return sorted(item.get("addressPrefix") for item in routes if item.get("addressPrefix"))


def main():
    global failed
    failed = False
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    group = az("group", "show", "-n", GROUP) or {}
    check(1, f"{GROUP} exists", group.get("name") == GROUP, group.get("name"))

    hub = az("network", "vnet", "show", "-g", GROUP, "-n", "vnet-hub") or {}
    records = az("network", "vnet", "show", "-g", GROUP, "-n", "vnet-records") or {}
    reporting = az("network", "vnet", "show", "-g", GROUP, "-n", "vnet-reporting") or {}
    check(2, "vnet-hub is 10.80.0.0/24", prefixes(hub) == ["10.80.0.0/24"], prefixes(hub))
    check(3, "vnet-records is 10.80.1.0/24", prefixes(records) == ["10.80.1.0/24"], prefixes(records))
    check(4, "vnet-reporting is 10.80.2.0/24", prefixes(reporting) == ["10.80.2.0/24"], prefixes(reporting))

    peer_rh = az("network", "vnet", "peering", "show", "-g", GROUP, "--vnet-name", "vnet-records", "-n", "peer-records-hub")
    peer_ph = az("network", "vnet", "peering", "show", "-g", GROUP, "--vnet-name", "vnet-reporting", "-n", "peer-reporting-hub")
    peer_rr = az("network", "vnet", "peering", "show", "-g", GROUP, "--vnet-name", "vnet-records", "-n", "peer-records-reporting")
    check(5, "records and reporting peer to the hub only",
          peer_rh is not None and peer_ph is not None and peer_rr is None,
          "missing hub peer or unexpected wing peer")

    for number, vnet, subnet in (
        (6, "vnet-hub", "AzureFirewallSubnet"),
        (7, "vnet-hub", "AzureFirewallManagementSubnet"),
        (8, "vnet-records", "snet-records"),
        (9, "vnet-records", "snet-records-store"),
        (10, "vnet-reporting", "snet-reporting"),
    ):
        off, found = subnet_outbound_off(vnet, subnet)
        check(number, f"{subnet} default outbound access is off", off, found)

    check(11, "vm-records has no public IP", not nic_has_public_ip("nic-records"), "public IP present")
    check(12, "vm-reporting has no public IP", not nic_has_public_ip("nic-reporting"), "public IP present")

    store = az("storage", "account", "show", "-g", GROUP, "-n", RECORDS_STORE) or {}
    check(13, f"{RECORDS_STORE} public network access is off",
          store.get("publicNetworkAccess") == "Disabled", store.get("publicNetworkAccess"))
    check(14, f"{RECORDS_STORE} shared keys are off",
          store.get("allowSharedKeyAccess") is False, store.get("allowSharedKeyAccess"))

    flow = az("storage", "account", "show", "-g", GROUP, "-n", FLOW_STORE) or {}
    check(15, f"{FLOW_STORE} shared keys are on",
          flow.get("allowSharedKeyAccess") is True, flow.get("allowSharedKeyAccess"))

    records_rules = nsg_rules("nsg-records")
    reporting_rules = nsg_rules("nsg-reporting")
    check(16, "nsg-records allows outbound TCP 443 to Internet",
          has_rule(records_rules, "Outbound", "Allow", "Internet"), "missing")
    check(17, "nsg-records allows outbound TCP 443 to the reporting wing",
          has_rule(records_rules, "Outbound", "Allow", "10.80.2.0/24"), "missing")
    check(18, "nsg-reporting allows outbound TCP 443 to Internet",
          has_rule(reporting_rules, "Outbound", "Allow", "Internet"), "missing")
    check(19, "nsg-reporting allows outbound TCP 443 to the records wing",
          has_rule(reporting_rules, "Outbound", "Allow", "10.80.1.0/24"), "missing")
    check(20, "machine network security groups have no inbound allow",
          inbound_allows(records_rules) == [] and inbound_allows(reporting_rules) == [],
          inbound_allows(records_rules) + inbound_allows(reporting_rules))

    firewall = az("network", "firewall", "show", "-g", GROUP, "-n", "afw-hub")
    if FIREWALL_ENABLED:
        check(21, "afw-hub is present", firewall is not None, "missing")
        records_routes = route_prefixes("rt-records")
        reporting_routes = route_prefixes("rt-reporting")
        check(22, "rt-records sends default and reporting via the firewall",
              records_routes == ["0.0.0.0/0", "10.80.2.0/24"], records_routes)
        check(23, "rt-reporting sends default and records via the firewall",
              reporting_routes == ["0.0.0.0/0", "10.80.1.0/24"], reporting_routes)
    else:
        check(21, "afw-hub is absent", firewall is None, "still present")
        records_routes = route_prefixes("rt-records")
        reporting_routes = route_prefixes("rt-reporting")
        check(22, "rt-records holds no user-defined route",
              records_routes == [], records_routes)
        check(23, "rt-reporting holds no user-defined route",
              reporting_routes == [], reporting_routes)

    check(24, "nsg-records denies all inbound traffic from the reporting wing",
          inbound_deny_priority(records_rules, REPORTING_WING) is not None, "missing")
    check(25, "nsg-reporting denies all inbound traffic from the records wing",
          inbound_deny_priority(reporting_rules, RECORDS_WING) is not None, "missing")
    check(26, "nsg-records-store allows records, then denies the rest of VirtualNetwork",
          store_inbound_ok(nsg_rules("nsg-records-store")), "rules missing or out of order")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
