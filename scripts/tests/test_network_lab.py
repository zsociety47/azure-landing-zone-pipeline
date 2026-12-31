#!/usr/bin/env python3
"""Text checks for the network lab Terraform. No Azure calls."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
VARIABLES = (ROOT / "infra/labs/network/variables.tf").read_text()
LOCALS = (ROOT / "infra/labs/network/locals.tf").read_text()
FIREWALL = (ROOT / "infra/labs/network/firewall.tf").read_text()
ROUTES = (ROOT / "infra/labs/network/routes.tf").read_text()
NSG = (ROOT / "infra/labs/network/nsg.tf").read_text()
NETWORK = (ROOT / "infra/labs/network/network.tf").read_text()
STORAGE = (ROOT / "infra/labs/network/storage.tf").read_text()
COMPUTE = (ROOT / "infra/labs/network/compute.tf").read_text()
MANAGEMENT_VARIABLES = (ROOT / "infra/environments/management/variables.tf").read_text()
MANAGEMENT_LOGS = (ROOT / "infra/environments/management/network-logs.tf").read_text()
LABS = json.loads((ROOT / "infra/environments/labs/labs.auto.tfvars.json").read_text())
VERIFY = (ROOT / "scripts/verify-network.py").read_text()
PROOFS = (ROOT / "scripts/verify-network-proofs.py").read_text()
TEARDOWN = (ROOT / "scripts/verify-teardown.py").read_text()
LAB_WORKFLOW = (ROOT / ".github/workflows/lab.yml").read_text()
PLATFORM_ROLES = (ROOT / "infra/environments/platform/labs_identity.tf").read_text()


def block(text, kind, name):
    match = re.search(rf'resource "{kind}" "{name}" \{{\n(.*?)\n\}}', text, re.DOTALL)
    return match.group(1) if match else ""


def nsg_rules():
    found = re.findall(r'resource "azurerm_network_security_rule" "(\w+)" \{\n(.*?)\n\}', NSG, re.DOTALL)
    return {
        name: {key: value.strip('"') for key, value in re.findall(r"^\s*(\w+)\s*=\s*(\S+)$", body, re.MULTILINE)}
        for name, body in found
    }


class NetworkLabTest(unittest.TestCase):
    def test_firewall_defaults_off(self):
        self.assertIn("default     = false", VARIABLES)
        self.assertIn("firewall_count = var.firewall_enabled ? 1 : 0", LOCALS)
        self.assertIn("count               = local.firewall_count", FIREWALL)
        self.assertIn("count                  = local.firewall_count", ROUTES)

    def test_firewall_on_creates_named_resources(self):
        self.assertIn('name                = "afw-hub"', FIREWALL)
        self.assertIn('name                = "afwp-hub"', FIREWALL)
        self.assertIn('sku                 = "Basic"', FIREWALL)
        self.assertIn('destination_fqdns = ["www.microsoft.com"]', FIREWALL)
        self.assertIn('destination_fqdns = ["example.com"]', FIREWALL)
        self.assertIn("AzureCloud", FIREWALL)

    def test_firewall_off_leaves_empty_route_tables(self):
        self.assertIn('name                          = "rt-records"', ROUTES)
        self.assertIn('name                          = "rt-reporting"', ROUTES)
        self.assertNotIn("azurerm_firewall.hub[0]", ROUTES.split("count")[0])

    def test_subnets_disable_default_outbound(self):
        self.assertEqual(NETWORK.count("default_outbound_access_enabled"), 5)
        self.assertEqual(NETWORK.count("default_outbound_access_enabled = false")
                         + NETWORK.count("default_outbound_access_enabled   = false"), 5)

    def test_nsg_lets_proof_traffic_reach_the_firewall(self):
        self.assertIn('destination_address_prefix  = "Internet"', NSG)
        self.assertEqual(NSG.count("#trivy:ignore:AVD-AZU-0051"), 2)
        self.assertIn("local.reporting_prefix", NSG)
        self.assertIn("local.records_prefix", NSG)
        outbound = [rule for rule in nsg_rules().values() if rule["direction"] == "Outbound"]
        self.assertTrue(outbound)
        self.assertEqual({rule["access"] for rule in outbound}, {"Allow"})

    def test_basic_policy_has_no_dns_block(self):
        policy = block(FIREWALL, "azurerm_firewall_policy", "hub")
        self.assertRegex(policy, r'sku\s*=\s*"Basic"')
        self.assertNotRegex(policy, r"(?m)^\s*dns\s*\{")
        self.assertNotIn("proxy_enabled", FIREWALL)

    def test_machine_groups_deny_inbound_from_other_wing(self):
        rules = nsg_rules()
        for name, group, source in (
            ("records_inbound_deny_reporting", "records", "local.reporting_prefix"),
            ("reporting_inbound_deny_records", "reporting", "local.records_prefix"),
        ):
            self.assertIn(name, rules)
            self.assert_deny_all(rules[name], group, source)

    def test_store_group_denies_vnet_below_records_allow(self):
        rules = nsg_rules()
        self.assertIn("store_inbound_deny_vnet", rules)
        deny = rules["store_inbound_deny_vnet"]
        self.assert_deny_all(deny, "records_store", "VirtualNetwork")
        self.assertGreater(int(deny["priority"]), int(rules["store_inbound_records"]["priority"]))
        self.assertLessEqual(int(deny["priority"]), 4096)

    def assert_deny_all(self, rule, group, source):
        self.assertEqual(rule["network_security_group_name"], f"azurerm_network_security_group.{group}.name")
        self.assertEqual((rule["direction"], rule["access"]), ("Inbound", "Deny"))
        self.assertEqual(rule["source_address_prefix"], source)
        for key in ("protocol", "source_port_range", "destination_port_range", "destination_address_prefix"):
            self.assertEqual(rule[key], "*")

    def test_records_store_closed_flow_store_keys_on(self):
        self.assertIn('public_network_access           = "Disabled"', STORAGE)
        self.assertIn("shared_access_key_enabled       = false", STORAGE)
        self.assertIn("shared_access_key_enabled       = true", STORAGE)
        self.assertIn("stflow", LOCALS)
        self.assertIn("company would turn shared keys off", STORAGE.lower())

    def test_machines_have_no_public_ip(self):
        self.assertNotIn("public_ip_address_id", COMPUTE)
        self.assertIn("Standard_D2as_v4", LOCALS)
        records = block(COMPUTE, "azurerm_linux_virtual_machine", "records")
        reporting = block(COMPUTE, "azurerm_linux_virtual_machine", "reporting")
        self.assertIn("azurerm_subnet_network_security_group_association.records", records)
        self.assertIn("azurerm_subnet_route_table_association.records", records)
        self.assertIn("azurerm_subnet_network_security_group_association.reporting", reporting)
        self.assertIn("azurerm_subnet_route_table_association.reporting", reporting)

    def test_management_switches_default_off(self):
        self.assertIn('variable "network_flow_logs_enabled"', MANAGEMENT_VARIABLES)
        self.assertIn('variable "network_firewall_logs_enabled"', MANAGEMENT_VARIABLES)
        self.assertIn("default     = false", MANAGEMENT_VARIABLES)
        self.assertIn('log_analytics_destination_type = "Dedicated"', MANAGEMENT_LOGS)
        self.assertIn('category = "AZFWNetworkRule"', MANAGEMENT_LOGS)
        self.assertIn('category = "AZFWApplicationRule"', MANAGEMENT_LOGS)
        self.assertNotIn("AzureFirewallNetworkRule", MANAGEMENT_LOGS)
        self.assertNotIn("AzureFirewallApplicationRule", MANAGEMENT_LOGS)
        self.assertIn("for_each = local.network_flow_targets", MANAGEMENT_LOGS)
        self.assertIn("var.network_flow_logs_enabled ?", MANAGEMENT_LOGS)
        switches = json.loads((ROOT / "infra/environments/management/network-logs.auto.tfvars.json").read_text())
        self.assertEqual(switches["network_flow_logs_enabled"], False)
        self.assertEqual(switches["network_firewall_logs_enabled"], False)

    def test_labs_list_includes_network(self):
        self.assertEqual(LABS["labs"]["network"]["expires_on"], "2027-01-31")
        self.assertTrue(LABS["labs"]["network"]["network_teardown"])
        self.assertIn('name        = "Lab Network Teardown (${var.name_suffix})"', PLATFORM_ROLES)
        self.assertIn("Microsoft.Network/virtualNetworks/subnets/write", PLATFORM_ROLES)
        self.assertIn("Microsoft.Network/networkSecurityGroups/join/action", PLATFORM_ROLES)
        self.assertIn("Microsoft.Network/routeTables/join/action", PLATFORM_ROLES)
        self.assertIn("Microsoft.Network/natGateways/write", PLATFORM_ROLES)
        self.assertIn("Microsoft.Network/natGateways/join/action", PLATFORM_ROLES)
        self.assertIn("Microsoft.Network/publicIPAddresses/join/action", PLATFORM_ROLES)

    def test_labs_list_includes_disk(self):
        self.assertEqual(LABS["labs"]["disk"]["expires_on"], "2027-01-31")
        self.assertTrue(LABS["labs"]["disk"]["network_teardown"])
        self.assertTrue(LABS["labs"]["disk"]["copies_group"])
        self.assertNotIn("copies_group", LABS["labs"]["network"])

    def test_lab_workflow_passes_firewall_only_for_network(self):
        self.assertIn("firewall:", LAB_WORKFLOW)
        self.assertIn("default: 'off'", LAB_WORKFLOW)
        self.assertEqual(LAB_WORKFLOW.count("TF_VAR_firewall_enabled=true"), 3)
        self.assertEqual(LAB_WORKFLOW.count("TF_VAR_firewall_enabled=false"), 3)
        self.assertIn('if [ "$LAB" = "network" ]; then', LAB_WORKFLOW)
        self.assertIn("Firewall: ${FIREWALL}", LAB_WORKFLOW)

    def test_verify_scripts_cover_firewall_on_and_off(self):
        self.assertIn("FIREWALL_ENABLED", VERIFY)
        self.assertIn("afw-hub is absent", VERIFY)
        self.assertIn("afw-hub is present", VERIFY)
        self.assertIn("firewall is off", PROOFS)
        self.assertIn("AZFWNetworkRule", PROOFS)
        self.assertIn("AZFWApplicationRule", PROOFS)
        self.assertNotIn("NTANetAnalytics", PROOFS)
        self.assertIn('if lab == "network":', TEARDOWN)
        self.assertIn("fl-vnet-", TEARDOWN)
        self.assertIn('"--location", "eastus"', TEARDOWN)
        self.assertNotIn("--watcher-name", TEARDOWN)
        self.assertIn("SKIP", TEARDOWN)


if __name__ == "__main__":
    unittest.main()
