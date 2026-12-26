#!/usr/bin/env python3
"""Text checks for the inventory platform allow-list. No Azure calls."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
ROLES = [
    "Azure Service Bus Data Sender",
    "Azure Service Bus Data Receiver",
    "Cognitive Services OpenAI User",
]
PLATFORM_LOCALS = (ROOT / "infra/environments/platform/locals.tf").read_text()
MODULE_VARIABLES = (ROOT / "infra/modules/lab/variables.tf").read_text()
MODULE_MAIN = (ROOT / "infra/modules/lab/main.tf").read_text()
VERIFY_PLATFORM = (ROOT / "scripts/verify-platform.py").read_text()
VERIFY_LABS = (ROOT / "scripts/verify-labs.py").read_text()
NEW_LAB = (ROOT / "scripts/new-lab-github.sh").read_text()
LABS = json.loads((ROOT / "infra/environments/labs/labs.auto.tfvars.json").read_text())


class InventoryPlatformTest(unittest.TestCase):
    def test_three_roles_are_on_every_allow_list(self):
        for role in ROLES:
            self.assertIn(f'"{role}"', PLATFORM_LOCALS)
            self.assertEqual(MODULE_VARIABLES.count(f'"{role}"'), 3)
            self.assertIn(f'"{role}"', VERIFY_PLATFORM)

    def test_inventory_lab_entry(self):
        inventory = LABS["labs"]["inventory"]
        self.assertEqual(inventory["expires_on"], "2027-01-31")
        self.assertEqual(
            inventory["group_roles"],
            ROLES + ["Storage Blob Data Owner", "Monitoring Metrics Publisher"],
        )
        self.assertTrue(inventory["app_settings_read"])
        self.assertTrue(inventory["callback_url_access"])
        self.assertTrue(inventory["platform_links"])
        self.assertTrue(inventory["sql_admin"])
        self.assertNotIn("sql_admin", LABS["labs"]["cost"])
        self.assertNotIn("sql_admin", LABS["labs"]["backup"])
        self.assertNotIn("sql_admin", LABS["labs"]["uptime"])

    def test_sql_admin_identity_has_no_role_assignment(self):
        self.assertIn('name                = "id-sqladmin-${var.name}"', MODULE_MAIN)
        self.assertIn("azurerm_role_assignment", MODULE_MAIN)
        self.assertNotIn("sql_admin[0].principal_id", MODULE_MAIN)
        self.assertIn("id-sqladmin-", VERIFY_LABS)
        self.assertIn("holds no role assignment anywhere", VERIFY_LABS)

    def test_github_script_sets_sql_admin_secret_on_apply_only(self):
        self.assertIn("AZURE_SQL_ADMIN_CLIENT_ID", NEW_LAB)
        self.assertIn('--env "$apply_env"', NEW_LAB)
        self.assertNotIn('AZURE_SQL_ADMIN_CLIENT_ID --env "$plan_env"', NEW_LAB)


if __name__ == "__main__":
    unittest.main()
