#!/usr/bin/env python3
"""Unit tests for scripts/verify-teardown.py. No Azure calls."""
import importlib.util
import io
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "verify_teardown", ROOT / "scripts/verify-teardown.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

SOURCE = (ROOT / "scripts/verify-teardown.py").read_text()


class VerifyTeardownTest(unittest.TestCase):
    def test_tag_keys_only(self):
        self.assertEqual(
            mod.tag_keys({"owner": "zeon", "project": "azure-landing-zone-pipeline", "expires-on": "2026-12-31"}),
            ["expires-on", "owner", "project"],
        )
        self.assertEqual(mod.tag_keys({}), [])
        self.assertEqual(mod.tag_keys(None), [])

    def test_failed_tag_check_prints_keys_not_values(self):
        def fake_az(*args):
            if args[:2] == ("account", "show"):
                return {"id": "example"}
            if args[:2] == ("group", "show"):
                return {
                    "name": "rg-cost-zeon01",
                    "tags": {
                        "owner": "secret-owner-value",
                        "project": "secret-project-value",
                    },
                }
            if args[:2] == ("resource", "list"):
                return [
                    {"name": "id-plan-cost"},
                    {"name": "id-workload-cost"},
                    {"name": "uami-cost"},
                ]
            return {"name": "present"}

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "cost"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("FAIL (found ['owner', 'project'])", output)
        self.assertNotIn("secret-owner-value", output)
        self.assertNotIn("secret-project-value", output)

    def test_az_errors_stay_out_of_the_log(self):
        self.assertNotIn("run.stderr", SOURCE)
        self.assertNotIn("print(run.stderr", SOURCE)

    def test_leftover_daily_logic_app_fails_check_2(self):
        def fake_az(*args):
            if args[:2] == ("account", "show"):
                return {"id": "example"}
            if args[:2] == ("group", "show"):
                return {
                    "name": "rg-cost-zeon01",
                    "tags": {
                        "owner": "zeon",
                        "project": "azure-landing-zone-pipeline",
                        "expires-on": "2027-01-31",
                    },
                }
            if args[:2] == ("resource", "list"):
                return [
                    {"name": "id-plan-cost"},
                    {"name": "id-workload-cost"},
                    {"name": "uami-cost"},
                    {"name": "logic-cost-daily"},
                ]
            return {"name": "present"}

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "cost"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("02  rg-cost-zeon01 contains exactly the three vended identities, with no Logic App, alert, or workbook left: FAIL", output)
        self.assertIn("logic-cost-daily", output)


if __name__ == "__main__":
    unittest.main()
