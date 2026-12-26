#!/usr/bin/env python3
"""Text checks for the uptime platform allow-list. No Azure calls."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
ROLE = "Monitoring Metrics Publisher"
PLATFORM_LOCALS = (ROOT / "infra/environments/platform/locals.tf").read_text()
MODULE_VARIABLES = (ROOT / "infra/modules/lab/variables.tf").read_text()
VERIFY_PLATFORM = (ROOT / "scripts/verify-platform.py").read_text()
LABS = json.loads((ROOT / "infra/environments/labs/labs.auto.tfvars.json").read_text())


class UptimePlatformTest(unittest.TestCase):
    def test_metrics_publisher_is_on_every_allow_list(self):
        self.assertIn(f'"{ROLE}"', PLATFORM_LOCALS)
        self.assertEqual(MODULE_VARIABLES.count(f'"{ROLE}"'), 3)
        self.assertIn(f'"{ROLE}"', VERIFY_PLATFORM)

    def test_uptime_holds_storage_owner_and_metrics_publisher(self):
        self.assertEqual(
            LABS["labs"]["uptime"]["group_roles"],
            ["Storage Blob Data Owner", ROLE],
        )
        self.assertTrue(LABS["labs"]["uptime"]["app_settings_read"])
        self.assertNotIn("app_settings_read", LABS["labs"]["cost"])
        self.assertNotIn("app_settings_read", LABS["labs"]["backup"])


if __name__ == "__main__":
    unittest.main()
