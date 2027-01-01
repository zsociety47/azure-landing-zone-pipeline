#!/usr/bin/env python3
"""Text checks for the disk lab Terraform. No Azure calls."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
VARIABLES = (ROOT / "infra/labs/disk/variables.tf").read_text()
LOCALS = (ROOT / "infra/labs/disk/locals.tf").read_text()
NETWORK = (ROOT / "infra/labs/disk/network.tf").read_text()
NSG = (ROOT / "infra/labs/disk/nsg.tf").read_text()
COMPUTE = (ROOT / "infra/labs/disk/compute.tf").read_text()
BACKUP = (ROOT / "infra/labs/disk/backup.tf").read_text()
ALERTS = (ROOT / "infra/labs/disk/alerts.tf").read_text()
DATA = (ROOT / "infra/labs/disk/data.tf").read_text()
MANAGEMENT_VARIABLES = (ROOT / "infra/environments/management/variables.tf").read_text()
MANAGEMENT_LOGS = (ROOT / "infra/environments/management/disk-logs.tf").read_text()
LABS = json.loads((ROOT / "infra/environments/labs/labs.auto.tfvars.json").read_text())
LABS_VARIABLES = (ROOT / "infra/environments/labs/variables.tf").read_text()
LABS_BACKUP_ROLES = (ROOT / "infra/environments/labs/disk-backup-roles.tf").read_text()
VERIFY = (ROOT / "scripts/verify-disk.py").read_text()
TEARDOWN = (ROOT / "scripts/verify-teardown.py").read_text()
TEARDOWN_DISK = (ROOT / "scripts/teardown-disk.py").read_text()
TEARDOWN_WORKFLOW = (ROOT / ".github/workflows/lab-teardown.yml").read_text()


class DiskLabTest(unittest.TestCase):
    def test_backup_instance_defaults_off(self):
        self.assertIn("default     = false", VARIABLES)
        self.assertIn("instance_count = var.backup_instance_enabled ? 1 : 0", LOCALS)
        self.assertIn("count = local.instance_count", BACKUP)
        self.assertNotIn("azurerm_role_assignment", BACKUP)

    def test_disk_lab_keeps_backup_instance_off(self):
        switches = json.loads(
            (ROOT / "infra/labs/disk/disk.auto.tfvars.json").read_text()
        )
        self.assertEqual(switches["backup_instance_enabled"], False)

    def test_machine_has_no_public_ip_and_uses_fitting_size(self):
        self.assertNotIn("public_ip_address_id", COMPUTE)
        self.assertIn("Standard_D2als_v6", LOCALS)
        self.assertIn('name                 = "disk-data"', COMPUTE)
        self.assertIn("disable_password_authentication = true", COMPUTE)

    def test_subnet_outbound_off_and_nat_on(self):
        self.assertIn("default_outbound_access_enabled = false", NETWORK)
        self.assertIn('name                    = "ng-disk"', NETWORK)
        self.assertIn('name                = "pip-disk"', NETWORK)
        self.assertIn("azurerm_subnet_nat_gateway_association", NETWORK)

    def test_nsg_allows_only_azurecloud_443(self):
        self.assertIn('destination_address_prefix  = "AzureCloud"', NSG)
        self.assertIn('destination_port_range      = "443"', NSG)
        self.assertIn('access                      = "Deny"', NSG)
        self.assertNotIn("Internet", NSG)
        self.assertNotIn('direction                   = "Inbound"', NSG)
        self.assertIn("network_security_group_id = azurerm_network_security_group.disk.id", NSG)

    def test_vault_lock_and_soft_delete_off(self):
        self.assertIn('soft_delete         = "Off"', BACKUP)
        self.assertIn('immutability        = "Disabled"', BACKUP)
        self.assertIn('redundancy          = "LocallyRedundant"', BACKUP)
        self.assertIn("SystemAssigned", BACKUP)
        self.assertIn("PT1H", BACKUP)
        self.assertIn("local.copies_group", BACKUP)
        self.assertNotIn("azurerm_resource_group.copies", DATA)

    def test_alert_uses_backup_health_event(self):
        self.assertIn('metric_name            = "BackupHealthEvent"', ALERTS)
        self.assertIn("local.platform_action_group_id", ALERTS)
        self.assertIn("Persistent Unhealthy", ALERTS)

    def test_vault_logs_switch_defaults_off(self):
        self.assertIn('variable "disk_vault_logs_enabled"', MANAGEMENT_VARIABLES)
        self.assertIn("default     = false", MANAGEMENT_VARIABLES)
        switches = json.loads(
            (ROOT / "infra/environments/management/disk-logs.auto.tfvars.json").read_text()
        )
        self.assertEqual(switches["disk_vault_logs_enabled"], False)
        self.assertIn("var.disk_vault_logs_enabled ?", MANAGEMENT_LOGS)
        self.assertIn('category = "CoreAzureBackup"', MANAGEMENT_LOGS)

    def test_labs_list_keeps_disk_flags(self):
        self.assertTrue(LABS["labs"]["disk"]["network_teardown"])
        self.assertTrue(LABS["labs"]["disk"]["copies_group"])
        self.assertTrue(LABS["labs"]["disk"]["platform_links"])
        self.assertFalse(LABS["labs"]["disk"]["disk_backup_roles"])
        self.assertIn("disk_backup_roles   = optional(bool, false)", LABS_VARIABLES)

    def test_vault_roles_are_gated_and_look_up_live_ids(self):
        self.assertIn('try(var.labs["disk"].disk_backup_roles, false)', LABS_BACKUP_ROLES)
        self.assertIn("count = local.disk_backup_roles ? 1 : 0", LABS_BACKUP_ROLES)
        self.assertIn('data "azurerm_data_protection_backup_vault" "disk"', LABS_BACKUP_ROLES)
        self.assertIn('data "azurerm_managed_disk" "disk_data"', LABS_BACKUP_ROLES)
        self.assertIn('role_definition_name             = "Disk Backup Reader"', LABS_BACKUP_ROLES)
        self.assertIn('role_definition_name             = "Disk Snapshot Contributor"', LABS_BACKUP_ROLES)
        self.assertIn('role_definition_name             = "Disk Restore Operator"', LABS_BACKUP_ROLES)
        self.assertIn("identity[0].principal_id", LABS_BACKUP_ROLES)
        self.assertEqual(LABS_BACKUP_ROLES.count("azurerm_role_assignment"), 3)
        self.assertNotIn("azurerm_data_protection_backup_instance", LABS_BACKUP_ROLES)

    def test_verify_and_teardown_cover_disk(self):
        self.assertIn("BACKUP_INSTANCE_ENABLED", VERIFY)
        self.assertIn("no backup instance is present", VERIFY)
        self.assertIn("repeatingTimeIntervals", VERIFY)
        self.assertNotIn("scheduleRepeatingTimeIntervals", VERIFY)
        self.assertIn('if lab == "disk":', TEARDOWN)
        self.assertIn("rg-diskcopies-", TEARDOWN)
        self.assertIn("stop-protection", TEARDOWN_DISK)
        self.assertIn("disk-restored", TEARDOWN_DISK)
        self.assertIn("python3 scripts/teardown-disk.py", TEARDOWN_WORKFLOW)
        self.assertIn("az extension add --name dataprotection", TEARDOWN_WORKFLOW)
        cleanup_at = TEARDOWN_WORKFLOW.index("name: Stop disk backup and remove copies")
        plan_at = TEARDOWN_WORKFLOW.index("name: Plan destroy")
        self.assertLess(cleanup_at, plan_at)


if __name__ == "__main__":
    unittest.main()
