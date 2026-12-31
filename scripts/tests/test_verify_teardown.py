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
        self.assertNotIn("print(run.stderr", SOURCE)
        self.assertNotIn("print(err", SOURCE)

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


def backup_clean_az(*args):
    if args[:2] == ("account", "show"):
        return {"id": "example"}
    if args[:2] == ("group", "show"):
        return {
            "name": "rg-backup-zeon01",
            "tags": {
                "owner": "zeon",
                "project": "azure-landing-zone-pipeline",
                "expires-on": "2027-01-31",
            },
        }
    if args[:2] == ("resource", "list"):
        return [
            {"name": "id-plan-backup"},
            {"name": "id-workload-backup"},
            {"name": "uami-backup"},
        ]
    if args[:3] == ("storage", "account", "show"):
        return None
    if args[:3] == ("storage", "container-rm", "show"):
        return {"name": "lab-backup"}
    if args[:3] == ("storage", "blob", "show"):
        return {"name": "landing-zone-backup.tfstate"}
    if args[:3] == ("role", "assignment", "list"):
        return []
    return {"name": "present"}


class VerifyBackupTeardownTest(unittest.TestCase):
    def test_account_gone_with_leftover_role_fails(self):
        def fake_az(*args):
            if args[:3] == ("role", "assignment", "list"):
                return [{
                    "roleDefinitionName": "Storage Blob Data Contributor",
                    "scope": "/subscriptions/example/resourceGroups/rg-backup-zeon01/providers/Microsoft.Storage/storageAccounts/stbackupzeon01",
                }]
            return backup_clean_az(*args)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "backup"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("07  by-hand Storage Blob Data Contributor is gone: FAIL", output)
        self.assertNotIn("/subscriptions/", output)

    def test_account_gone_with_link_still_listed_fails(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=backup_clean_az), mock.patch.object(
            mod, "backup_log_link_listed", return_value=True
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "backup"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("06  backup log link is off and the diagnostic setting is gone: FAIL", output)
        self.assertIn("link still listed", output)

    def test_clean_backup_teardown_passes(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=backup_clean_az), mock.patch.object(
            mod, "backup_log_link_listed", return_value=False
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "backup"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("05  stbackupzeon01 is gone: PASS", output)
        self.assertIn("06  backup log link is off and the diagnostic setting is gone: PASS", output)
        self.assertIn("07  by-hand Storage Blob Data Contributor is gone: PASS", output)


def uptime_clean_az(*args):
    if args[:2] == ("account", "show"):
        return {"id": "example"}
    if args[:2] == ("group", "show"):
        return {
            "name": "rg-uptime-zeon01",
            "tags": {
                "owner": "zeon",
                "project": "azure-landing-zone-pipeline",
                "expires-on": "2027-01-31",
            },
        }
    if args[:2] == ("resource", "list"):
        return [
            {"name": "id-plan-uptime"},
            {"name": "id-workload-uptime"},
            {"name": "uami-uptime"},
        ]
    if args[:3] == ("storage", "account", "show"):
        return None
    if args[:3] == ("storage", "container-rm", "show"):
        return {"name": "lab-uptime"}
    if args[:3] == ("storage", "blob", "show"):
        return {"name": "landing-zone-uptime.tfstate"}
    if args[:3] == ("role", "assignment", "list"):
        return []
    return {"name": "present"}


class VerifyUptimeTeardownTest(unittest.TestCase):
    def test_page_account_gone_with_leftover_role_fails(self):
        def fake_az(*args):
            if args[:3] == ("role", "assignment", "list"):
                return [{
                    "roleDefinitionName": "Storage Blob Data Contributor",
                    "scope": "/subscriptions/example/resourceGroups/rg-uptime-zeon01/providers/Microsoft.Storage/storageAccounts/stuptimepagezeon01",
                }]
            return uptime_clean_az(*args)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "uptime"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("07  by-hand Storage Blob Data Contributor is gone: FAIL", output)
        self.assertNotIn("/subscriptions/", output)

    def test_clean_uptime_teardown_passes(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=uptime_clean_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "uptime"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("05  stuptimehostzeon01 is gone: PASS", output)
        self.assertIn("06  stuptimepagezeon01 is gone: PASS", output)
        self.assertIn("07  by-hand Storage Blob Data Contributor is gone: PASS", output)


def inventory_clean_az(*args):
    if args[:2] == ("account", "show"):
        return {"id": "example"}
    if args[:2] == ("group", "show"):
        return {
            "name": "rg-inventory-zeon01",
            "tags": {
                "owner": "zeon",
                "project": "azure-landing-zone-pipeline",
                "expires-on": "2027-01-31",
            },
        }
    if args[:2] == ("resource", "list"):
        return [
            {"name": "id-plan-inventory"},
            {"name": "id-workload-inventory"},
            {"name": "uami-inventory"},
            {"name": "id-sqladmin-inventory"},
        ]
    if args[:3] == ("storage", "container-rm", "show"):
        return {"name": "lab-inventory"}
    if args[:3] == ("storage", "blob", "show"):
        return {"name": "landing-zone-inventory.tfstate"}
    if args[:3] == ("storage", "account", "show"):
        return None
    return {"name": "present"}


class VerifyInventoryTeardownTest(unittest.TestCase):
    def test_sql_admin_lab_wants_four_identities(self):
        self.assertTrue(mod.lab_wants_sql_admin("inventory"))
        self.assertFalse(mod.lab_wants_sql_admin("uptime"))

    def test_missing_sql_admin_identity_fails_check_2(self):
        def fake_az(*args):
            if args[:2] == ("resource", "list"):
                return [
                    {"name": "id-plan-inventory"},
                    {"name": "id-workload-inventory"},
                    {"name": "uami-inventory"},
                ]
            return inventory_clean_az(*args)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "inventory"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("02  rg-inventory-zeon01 contains exactly the four vended identities", output)

    def test_clean_inventory_teardown_passes(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=inventory_clean_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "inventory"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("02  rg-inventory-zeon01 contains exactly the four vended identities, with no Logic App, alert, or workbook left: PASS", output)
        self.assertIn("05  stinventoryhostzeon01 is gone: PASS", output)


def network_clean_az(*args):
    if args[:2] == ("account", "show"):
        return {"id": "example"}
    if args[:2] == ("group", "show"):
        return {
            "name": "rg-network-zeon01",
            "tags": {
                "owner": "zeon",
                "project": "azure-landing-zone-pipeline",
                "expires-on": "2027-01-31",
            },
        }
    if args[:2] == ("resource", "list"):
        return [
            {"name": "id-plan-network"},
            {"name": "id-workload-network"},
            {"name": "uami-network"},
        ]
    if args[:3] == ("storage", "container-rm", "show"):
        return {"name": "lab-network"}
    if args[:3] == ("storage", "blob", "show"):
        return {"name": "landing-zone-network.tfstate"}
    if args[:3] == ("network", "firewall", "show"):
        return None
    if args[:3] == ("network", "public-ip", "list"):
        return []
    if args[:3] == ("storage", "account", "show"):
        return None
    if args[:2] == ("vm", "list"):
        return []
    return {"name": "present"}


class VerifyNetworkTeardownTest(unittest.TestCase):
    def test_flow_log_list_uses_location_only(self):
        self.assertIn('["az", "network", "watcher", "flow-log", "list", "--location", "eastus", "-o", "json"]', SOURCE)
        self.assertNotIn("--watcher-name", SOURCE)

    def test_list_flow_logs_refused_when_az_denies(self):
        denied = mock.Mock(returncode=1, stdout="", stderr="AuthorizationFailed: denied")
        with mock.patch.object(mod.subprocess, "run", return_value=denied):
            self.assertEqual(mod.list_flow_logs(), ("refused", None, None))

    def test_list_flow_logs_keeps_only_the_error_code(self):
        failed = mock.Mock(
            returncode=1,
            stdout="",
            stderr="ERROR: (SomethingElse) subscription [id] denied",
        )
        with mock.patch.object(mod.subprocess, "run", return_value=failed):
            self.assertEqual(mod.list_flow_logs(), ("failed", None, "SomethingElse"))

    def test_leftover_firewall_fails(self):
        def fake_az(*args):
            if args[:3] == ("network", "firewall", "show"):
                return {"name": "afw-hub"}
            return network_clean_az(*args)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch.object(
            mod, "list_flow_logs", return_value=("ok", [], None)
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "network"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("05  afw-hub is gone: FAIL", output)

    def test_clean_network_teardown_passes(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=network_clean_az), mock.patch.object(
            mod, "list_flow_logs", return_value=("ok", [], None)
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "network"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("05  afw-hub is gone: PASS", output)
        self.assertIn("07  no virtual network flow log settings remain: PASS", output)
        self.assertIn("08  stflowzeon01 is gone: PASS", output)
        self.assertIn("10  no machines remain in the network group: PASS", output)

    def test_leftover_flow_log_fails(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=network_clean_az), mock.patch.object(
            mod, "list_flow_logs", return_value=("ok", [{"name": "fl-vnet-hub"}], None)
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "network"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("07  no virtual network flow log settings remain: FAIL", output)
        self.assertIn("fl-vnet-hub", output)

    def test_refused_flow_log_list_skips(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=network_clean_az), mock.patch.object(
            mod, "list_flow_logs", return_value=("refused", None, "AuthorizationFailed")
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "network"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("07  no virtual network flow log settings remain: SKIP", output)
        self.assertIn("list refused", output)
        self.assertNotIn("07  no virtual network flow log settings remain: PASS", output)

    def test_unreadable_flow_log_list_skips_with_error_code_only(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=network_clean_az), mock.patch.object(
            mod, "list_flow_logs", return_value=("failed", None, "SomethingElse")
        ), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "network"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("07  no virtual network flow log settings remain: SKIP (SomethingElse)", output)
        self.assertNotIn("07  no virtual network flow log settings remain: PASS", output)
        self.assertNotIn("subscription", output)


def disk_clean_az(*args):
    if args[:2] == ("account", "show"):
        return {"id": "example"}
    if args[:2] == ("group", "show"):
        name = args[args.index("-n") + 1] if "-n" in args else ""
        if name == "rg-diskcopies-zeon01":
            return {"name": "rg-diskcopies-zeon01"}
        return {
            "name": "rg-disk-zeon01",
            "tags": {
                "owner": "zeon",
                "project": "azure-landing-zone-pipeline",
                "expires-on": "2027-01-31",
            },
        }
    if args[:2] == ("resource", "list"):
        group = args[args.index("-g") + 1] if "-g" in args else ""
        if group == "rg-diskcopies-zeon01":
            return []
        return [
            {"name": "id-plan-disk"},
            {"name": "id-workload-disk"},
            {"name": "uami-disk"},
        ]
    if args[:3] == ("storage", "container-rm", "show"):
        return {"name": "lab-disk"}
    if args[:3] == ("storage", "blob", "show"):
        return {"name": "landing-zone-disk.tfstate"}
    if args[:3] == ("dataprotection", "backup-vault", "show"):
        return None
    if args[:2] == ("vm", "show"):
        return None
    if args[:3] == ("network", "nat", "gateway"):
        return None
    if args[:3] == ("network", "public-ip", "list"):
        return []
    if args[:2] == ("disk", "show"):
        return None
    if args[:2] == ("vm", "list"):
        return []
    return {"name": "present"}


class VerifyDiskTeardownTest(unittest.TestCase):
    def test_clean_disk_teardown_passes(self):
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=disk_clean_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "disk"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("05  bvault-disk is gone: PASS", output)
        self.assertIn("09  rg-diskcopies-zeon01 still exists: PASS", output)
        self.assertIn("10  rg-diskcopies-zeon01 holds no leftover copies: PASS", output)
        self.assertIn("11  disk-restored is gone: PASS", output)

    def test_leftover_copies_fail(self):
        def fake_az(*args):
            if args[:2] == ("resource", "list") and "-g" in args and args[args.index("-g") + 1] == "rg-diskcopies-zeon01":
                return [{"name": "snap-leftover"}]
            return disk_clean_az(*args)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["verify-teardown.py", "disk"])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("10  rg-diskcopies-zeon01 holds no leftover copies: FAIL", output)
        self.assertIn("snap-leftover", output)


if __name__ == "__main__":
    unittest.main()
