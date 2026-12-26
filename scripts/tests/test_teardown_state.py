#!/usr/bin/env python3
"""Unit tests for scripts/teardown-state.py. No Azure calls."""
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "teardown_state", ROOT / "scripts/teardown-state.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

WORKFLOW_ID = "/subscriptions/example/resourceGroups/rg-cost/providers/Microsoft.Logic/workflows/logic-cost"


def write_state(payload):
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    handle.write(json.dumps(payload))
    handle.close()
    return handle.name


def run_main(path):
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        code = mod.main(["teardown-state.py", path])
    finally:
        sys.stdout = old
    return code, buf.getvalue()


def resource(address, resource_type, values, mode="managed"):
    return {
        "address": address,
        "mode": mode,
        "type": resource_type,
        "name": address.split(".")[-1],
        "values": values,
    }


class TeardownStateTest(unittest.TestCase):
    def test_match(self):
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [
                        resource(
                            "azurerm_logic_app_workflow.cost",
                            "azurerm_logic_app_workflow",
                            {"id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_trigger_http_request.budget_alert",
                            "azurerm_logic_app_trigger_http_request",
                            {"logic_app_id": WORKFLOW_ID.upper()},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.query_cost",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.read_workspace",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.query_changes",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.select_cost",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.table_cost",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.select_changes",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.table_changes",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.send_email",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                    ]
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "azurerm_logic_app_action_custom.query_changes",
                "azurerm_logic_app_action_custom.query_cost",
                "azurerm_logic_app_action_custom.read_workspace",
                "azurerm_logic_app_action_custom.select_changes",
                "azurerm_logic_app_action_custom.select_cost",
                "azurerm_logic_app_action_custom.send_email",
                "azurerm_logic_app_action_custom.table_changes",
                "azurerm_logic_app_action_custom.table_cost",
                "azurerm_logic_app_trigger_http_request.budget_alert",
            ],
        )
        self.assertNotIn(WORKFLOW_ID, out)
        self.assertNotIn("example", out)

    def test_no_parent_workflow(self):
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [
                        resource(
                            "azurerm_logic_app_action_custom.query_cost",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": WORKFLOW_ID},
                        ),
                    ]
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_other_resource_types(self):
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [
                        resource(
                            "azurerm_logic_app_workflow.cost",
                            "azurerm_logic_app_workflow",
                            {"id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_monitor_action_group.logic",
                            "azurerm_monitor_action_group",
                            {"id": WORKFLOW_ID + "/actionGroups/ag"},
                        ),
                    ]
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_child_module(self):
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [],
                    "child_modules": [
                        {
                            "address": "module.logic",
                            "resources": [
                                resource(
                                    "module.logic.azurerm_logic_app_workflow.cost",
                                    "azurerm_logic_app_workflow",
                                    {"id": WORKFLOW_ID},
                                ),
                                resource(
                                    "module.logic.azurerm_logic_app_trigger_http_request.budget_alert",
                                    "azurerm_logic_app_trigger_http_request",
                                    {"logic_app_id": WORKFLOW_ID},
                                ),
                            ],
                        }
                    ],
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            ["module.logic.azurerm_logic_app_trigger_http_request.budget_alert"],
        )

    def test_empty_state(self):
        path = write_state({})
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_second_workflow_children_are_dropped(self):
        daily_id = WORKFLOW_ID.replace("logic-cost", "logic-cost-daily")
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [
                        resource(
                            "azurerm_logic_app_workflow.cost",
                            "azurerm_logic_app_workflow",
                            {"id": WORKFLOW_ID},
                        ),
                        resource(
                            "azurerm_logic_app_workflow.daily",
                            "azurerm_logic_app_workflow",
                            {"id": daily_id},
                        ),
                        resource(
                            "azurerm_logic_app_trigger_recurrence.daily",
                            "azurerm_logic_app_trigger_recurrence",
                            {"logic_app_id": daily_id},
                        ),
                        resource(
                            "azurerm_logic_app_action_custom.query_last7",
                            "azurerm_logic_app_action_custom",
                            {"logic_app_id": daily_id},
                        ),
                    ]
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "azurerm_logic_app_action_custom.query_last7",
                "azurerm_logic_app_trigger_recurrence.daily",
            ],
        )
        self.assertNotIn(daily_id, out)

    def test_static_website_is_dropped(self):
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [
                        resource(
                            "azurerm_storage_account.page",
                            "azurerm_storage_account",
                            {"id": "/subscriptions/example/storageAccounts/page"},
                        ),
                        resource(
                            "azurerm_storage_account_static_website.page",
                            "azurerm_storage_account_static_website",
                            {"id": "/subscriptions/example/storageAccounts/page"},
                        ),
                    ]
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ["azurerm_storage_account_static_website.page"])
        self.assertNotIn("example", out)

    def test_state_without_static_website_prints_none(self):
        path = write_state({
            "values": {
                "root_module": {
                    "resources": [
                        resource(
                            "azurerm_storage_account.page",
                            "azurerm_storage_account",
                            {"id": "/subscriptions/example/storageAccounts/page"},
                        ),
                    ]
                }
            }
        })
        code, out = run_main(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
