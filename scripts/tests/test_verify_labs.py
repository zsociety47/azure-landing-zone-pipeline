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


if __name__ == "__main__":
    unittest.main()
