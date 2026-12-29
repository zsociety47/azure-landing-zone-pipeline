#!/usr/bin/env python3
"""Text checks for the network lab Terraform. No Azure calls."""
import json
import pathlib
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
        self.assertNotIn('access                      = "Deny"', NSG)

    def test_records_store_closed_flow_store_keys_on(self):
        self.assertIn('public_network_access           = "Disabled"', STORAGE)
        self.assertIn("shared_access_key_enabled       = false", STORAGE)
        self.assertIn("shared_access_key_enabled       = true", STORAGE)
        self.assertIn("stflow", LOCALS)
        self.assertIn("company would turn shared keys off", STORAGE.lower())

    def test_machines_have_no_public_ip(self):
        self.assertNotIn("public_ip_address_id", COMPUTE)
        self.assertIn("Standard_B2als_v2", LOCALS)

    def test_management_switches_default_off(self):
        self.assertIn('variable "network_flow_logs_enabled"', MANAGEMENT_VARIABLES)
        self.assertIn('variable "network_firewall_logs_enabled"', MANAGEMENT_VARIABLES)
        self.assertIn("default     = false", MANAGEMENT_VARIABLES)
        self.assertIn('log_analytics_destination_type = "Dedicated"', MANAGEMENT_LOGS)
        self.assertIn("for_each = local.network_flow_targets", MANAGEMENT_LOGS)
        self.assertIn("var.network_flow_logs_enabled ?", MANAGEMENT_LOGS)

    def test_labs_list_includes_network(self):
        self.assertEqual(LABS["labs"]["network"]["expires_on"], "2027-01-31")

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


if __name__ == "__main__":
    unittest.main()
