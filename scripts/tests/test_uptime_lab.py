#!/usr/bin/env python3
"""Text checks for the uptime lab Terraform. No Azure calls."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
STORAGE = (ROOT / "infra/labs/uptime/storage.tf").read_text()
FUNCTION = (ROOT / "infra/labs/uptime/function.tf").read_text()
INSIGHTS = (ROOT / "infra/labs/uptime/insights.tf").read_text()
ALERTS = (ROOT / "infra/labs/uptime/alerts.tf").read_text()
WEBTEST = (ROOT / "infra/labs/uptime/webtest.tf").read_text()
LOCALS = (ROOT / "infra/labs/uptime/locals.tf").read_text()
LAB = (ROOT / ".github/workflows/lab.yml").read_text()


class UptimeLabTest(unittest.TestCase):
    def test_shared_keys_off_on_both_accounts(self):
        self.assertEqual(STORAGE.count("shared_access_key_enabled       = false"), 2)
        self.assertIn("#trivy:ignore:AVD-AZU-0012", STORAGE)

    def test_function_uses_identity_and_python_313(self):
        self.assertIn('storage_authentication_type       = "UserAssignedIdentity"', FUNCTION)
        self.assertIn('runtime_version                                = "3.13"', FUNCTION)
        self.assertIn("webdeploy_publish_basic_authentication_enabled = false", FUNCTION)
        self.assertIn("uami-uptime", (ROOT / "infra/labs/uptime/data.tf").read_text())
        self.assertNotIn("storage_access_key", FUNCTION)

    def test_insights_links_workspace_and_turns_local_auth_off(self):
        self.assertIn("workspace_id                 = local.platform_workspace_id", INSIGHTS)
        self.assertIn("local_authentication_enabled = false", INSIGHTS)
        self.assertIn("log-platform-${var.name_suffix}", LOCALS)
        function = (ROOT / "infra/labs/uptime/function.tf").read_text()
        self.assertIn('APPLICATIONINSIGHTS_AUTHENTICATION_STRING = "Authorization=AAD;ClientId=', function)

    def test_alerts_scope_to_insights_and_name_the_target(self):
        self.assertIn("scopes                  = [azurerm_application_insights.uptime.id]", ALERTS)
        self.assertIn("target = tostring(payload.target)", LOCALS)
        self.assertIn("ago(10m)", LOCALS)
        self.assertIn("ago(15m)", LOCALS)
        self.assertIn("window_duration         = \"PT10M\"", ALERTS)
        self.assertEqual(ALERTS.count("skip_query_validation   = false"), 2)
        self.assertIn("traces", LOCALS)
        self.assertIn("timestamp", LOCALS)
        self.assertIn("message startswith", LOCALS)
        self.assertNotIn("AppTraces", LOCALS)
        self.assertNotIn("TimeGenerated", LOCALS)
        self.assertNotIn("ag-platform", ALERTS)

    def test_publish_requests_remote_build_and_lists_the_function(self):
        publish = (ROOT / "scripts/publish-uptime.py").read_text()
        self.assertIn('"--build-remote", "true"', publish)
        self.assertIn("uptime_check", publish)
        self.assertIn("functionapp\", \"function\", \"list\"", publish)
        self.assertIn("def redact", publish)

    def test_web_test_is_off_by_default(self):
        self.assertIn("count = var.web_test_enabled ? 1 : 0", WEBTEST)
        self.assertIn("failed_location_count = 3", WEBTEST)

    def test_lab_code_has_no_role_assignments(self):
        folder = ROOT / "infra/labs/uptime"
        text = "\n".join(path.read_text() for path in folder.glob("*.tf"))
        self.assertNotIn("azurerm_role_assignment", text)

    def test_workflow_publishes_uptime_after_apply(self):
        self.assertIn("Publish uptime function code", LAB)
        self.assertIn("scripts/publish-uptime.py", LAB)
        self.assertIn("TF_VAR_alert_phone: ${{ secrets.ALERT_PHONE }}", LAB)


if __name__ == "__main__":
    unittest.main()
