#!/usr/bin/env python3
"""Text checks for the backup lab Terraform. No Azure calls."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOCALS = (ROOT / "infra/labs/backup/locals.tf").read_text()
STORAGE = (ROOT / "infra/labs/backup/storage.tf").read_text()
ALERTS = (ROOT / "infra/labs/backup/alerts.tf").read_text()
LOGIC = (ROOT / "infra/labs/backup/logic-daily.tf").read_text()
LINKS = (ROOT / "infra/environments/management/lab-storage-log-links.auto.tfvars.json").read_text()
LOGS = (ROOT / "infra/environments/management/lab-storage-logs.tf").read_text()
MANAGEMENT_LOCALS = (ROOT / "infra/environments/management/locals.tf").read_text()
MANAGEMENT_VARIABLES = (ROOT / "infra/environments/management/variables.tf").read_text()


class BackupLabTest(unittest.TestCase):
    def test_status_code_is_cast(self):
        self.assertIn("toint(StatusCode)", LOCALS)
        self.assertNotIn("StatusCode >= 200", LOCALS)

    def test_empty_day_still_prints_zero(self):
        self.assertIn("print Total = toscalar", LOCALS)
        self.assertIn("print Uploads = toscalar", LOCALS)
        self.assertIn("where Uploads == 0", LOCALS)

    def test_shared_keys_off_and_grs(self):
        self.assertIn("shared_access_key_enabled       = false", STORAGE)
        self.assertIn('account_replication_type        = "GRS"', STORAGE)
        self.assertIn("versioning_enabled = true", STORAGE)
        self.assertIn("#trivy:ignore:AVD-AZU-0012", STORAGE)

    def test_alert_scoped_to_storage_not_workspace(self):
        self.assertIn("scopes                  = [azurerm_storage_account.files.id]", ALERTS)
        self.assertNotIn("log-platform", ALERTS)
        self.assertIn("skip_query_validation   = true", ALERTS)

    def test_uploads_stopped_alert_is_stateful(self):
        self.assertIn("auto_mitigation_enabled = true", ALERTS)
        self.assertNotIn("mute_actions_after_alert_duration", ALERTS)

    def test_failed_query_does_not_send_email(self):
        self.assertIn('Query_uploads = ["Succeeded"]', LOGIC)

    def test_log_link_lists_backup_account(self):
        self.assertIn('{"lab_storage_log_links": ["backup/stbackupzeon01"]}', LINKS)
        self.assertIn("default     = []", MANAGEMENT_VARIABLES)
        self.assertIn("blobServices/default", MANAGEMENT_LOCALS)
        self.assertNotIn("azurerm_storage_account", LOGS)
        self.assertNotIn("azurerm_storage_account", MANAGEMENT_LOCALS)


if __name__ == "__main__":
    unittest.main()
