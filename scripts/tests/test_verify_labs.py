#!/usr/bin/env python3
"""Unit tests for scripts/verify-labs.py. No Azure calls."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "verify_labs", ROOT / "scripts/verify-labs.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


class VerifyLabsTest(unittest.TestCase):
    def test_cost_roles_include_workspace(self):
        want = mod.uami_role_wants({
            "subscription_roles": ["Cost Management Reader"],
            "workspace_roles": ["Log Analytics Data Reader"],
        })
        self.assertEqual(
            want,
            [
                ("Cost Management Reader", "subscription"),
                ("Log Analytics Data Reader", "platform workspace"),
            ],
        )

    def test_missing_workspace_roles_are_empty(self):
        want = mod.uami_role_wants({
            "subscription_roles": ["Cost Management Reader"],
        })
        self.assertEqual(want, [("Cost Management Reader", "subscription")])

    def test_extra_workspace_role_is_not_invented(self):
        want = mod.uami_role_wants({})
        self.assertEqual(want, [])

    def test_group_roles_are_lab_group_only(self):
        want = mod.uami_role_wants({
            "group_roles": ["Storage Blob Data Owner"],
        })
        self.assertEqual(want, [("Storage Blob Data Owner", "lab group")])

    def test_uptime_group_roles_include_metrics_publisher(self):
        want = mod.uami_role_wants({
            "group_roles": ["Storage Blob Data Owner", "Monitoring Metrics Publisher"],
        })
        self.assertEqual(
            want,
            [
                ("Monitoring Metrics Publisher", "lab group"),
                ("Storage Blob Data Owner", "lab group"),
            ],
        )

    def test_inventory_group_roles_are_lab_group_only(self):
        want = mod.uami_role_wants({
            "group_roles": [
                "Azure Service Bus Data Sender",
                "Azure Service Bus Data Receiver",
                "Cognitive Services OpenAI User",
                "Storage Blob Data Owner",
                "Monitoring Metrics Publisher",
            ],
        })
        self.assertEqual(
            want,
            [
                ("Azure Service Bus Data Receiver", "lab group"),
                ("Azure Service Bus Data Sender", "lab group"),
                ("Cognitive Services OpenAI User", "lab group"),
                ("Monitoring Metrics Publisher", "lab group"),
                ("Storage Blob Data Owner", "lab group"),
            ],
        )

    def test_backup_wants_workspace_role_only(self):
        want = mod.uami_role_wants({
            "workspace_roles": ["Log Analytics Data Reader"],
            "platform_links": True,
        })
        self.assertEqual(want, [("Log Analytics Data Reader", "platform workspace")])

    def test_cost_lab_down_when_only_identities_remain(self):
        state, found = mod.cost_lab_state([
            {"name": "id-plan-cost", "type": "Microsoft.ManagedIdentity/userAssignedIdentities"},
            {"name": "id-workload-cost", "type": "Microsoft.ManagedIdentity/userAssignedIdentities"},
            {"name": "uami-cost", "type": "Microsoft.ManagedIdentity/userAssignedIdentities"},
        ])
        self.assertEqual(state, "down")
        self.assertEqual(found["workbooks"], 0)

    def test_cost_lab_up_when_daily_alert_and_workbook_exist(self):
        resources = [
            {"name": name, "type": "Microsoft.Logic/workflows"}
            for name in mod.COST_UP_NAMES
        ]
        resources.append({
            "name": "7c0a57d0-14e2-4b8a-9c31-7b6e5d4a2f10",
            "type": "Microsoft.Insights/workbooks",
        })
        state, found = mod.cost_lab_state(resources)
        self.assertEqual(state, "up")
        self.assertEqual(found["workbooks"], 1)

    def test_cost_lab_partial_when_daily_app_is_missing(self):
        resources = [
            {"name": "logic-cost", "type": "Microsoft.Logic/workflows"},
            {"name": "ag-cost-logic", "type": "Microsoft.Insights/actionGroups"},
            {"name": "alert-logic-cost-failed", "type": "Microsoft.Insights/metricAlerts"},
        ]
        state, found = mod.cost_lab_state(resources)
        self.assertEqual(state, "partial")
        self.assertIn("logic-cost-daily", found["missing"])
        self.assertIn("alert-logic-cost-daily-failed", found["missing"])



if __name__ == "__main__":
    unittest.main()
