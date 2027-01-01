#!/usr/bin/env python3
"""Unit tests for scripts/teardown-disk.py. No Azure calls."""
import importlib.util
import io
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "teardown_disk", ROOT / "scripts/teardown-disk.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

SOURCE = (ROOT / "scripts/teardown-disk.py").read_text()
WORKFLOW = (ROOT / ".github/workflows/lab-teardown.yml").read_text()
PLATFORM = (ROOT / "scripts/verify-platform.py").read_text()


class TeardownDiskTest(unittest.TestCase):
    def test_not_found_vault_prints_clean_and_continues(self):
        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            if args[:3] == ("dataprotection", "backup-vault", "show"):
                return None, "not_found"
            if args[:2] == ("snapshot", "list"):
                return [], None
            if args[:2] == ("disk", "list"):
                return [], None
            if args[:2] == ("disk", "show"):
                return None, "not_found"
            return None, "failed"

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main()
        self.assertEqual(code, 0)
        self.assertIn("No backup vault to clean.", buf.getvalue())

    def test_other_vault_failure_exits_one(self):
        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            if args[:3] == ("dataprotection", "backup-vault", "show"):
                return None, "failed"
            return [], None

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main()
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Could not read the backup vault.", output)
        self.assertNotIn("No backup vault to clean.", output)

    def test_timeout_is_not_treated_as_missing_vault(self):
        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            if args[:3] == ("dataprotection", "backup-vault", "show"):
                return None, "timeout"
            return [], None

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main()
        self.assertEqual(code, 1)
        self.assertNotIn("No backup vault to clean.", buf.getvalue())

    def test_delete_timeout_is_longer_than_read_timeout(self):
        self.assertGreater(mod.DELETE_TIMEOUT, 60)
        self.assertIn("timeout=DELETE_TIMEOUT", SOURCE)

    def test_workflow_installs_dataprotection_extension(self):
        self.assertIn("az extension add --name dataprotection", WORKFLOW)
        install_at = WORKFLOW.index("name: Install dataprotection extension")
        cleanup_at = WORKFLOW.index("name: Stop disk backup and remove copies")
        self.assertLess(install_at, cleanup_at)

    def test_check_11_expects_copies_group_teardown(self):
        self.assertIn('spec.get("copies_group") is True', PLATFORM)
        self.assertIn('f"rg-{lab}copies-{SUFFIX}"', PLATFORM)

    def _cleanup_az(self, delete_err, show_results):
        shows = list(show_results)

        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            if args[:3] == ("dataprotection", "backup-vault", "show"):
                return {"name": "bvault-disk"}, None
            if args[:3] == ("dataprotection", "backup-instance", "list"):
                if getattr(fake_az, "listed", False):
                    return [], None
                fake_az.listed = True
                return [{"name": "backup-disk-data"}], None
            if args[:3] == ("dataprotection", "backup-instance", "stop-protection"):
                return None, "failed"
            if args[:3] == ("dataprotection", "backup-instance", "delete"):
                return None, delete_err
            if args[:3] == ("dataprotection", "backup-instance", "show"):
                return shows.pop(0)
            if args[:2] == ("snapshot", "list"):
                return [], None
            if args[:2] == ("disk", "list"):
                return [], None
            if args[:2] == ("disk", "show"):
                return None, "not_found"
            return None, "failed"

        return fake_az

    def test_delete_cli_failure_succeeds_when_instance_is_gone(self):
        fake_az = self._cleanup_az("failed", [(None, "not_found")])
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main()
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Stop protection refused or failed for backup-disk-data.", output)
        self.assertIn("Deleted backup instance backup-disk-data.", output)
        self.assertNotIn("Could not delete backup instance backup-disk-data.", output)

    def test_delete_not_found_counts_as_done(self):
        fake_az = self._cleanup_az("not_found", [])
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main()
        self.assertEqual(code, 0)
        self.assertIn("Deleted backup instance backup-disk-data.", buf.getvalue())

    def test_delete_failure_waits_until_instance_is_gone(self):
        fake_az = self._cleanup_az(
            "failed",
            [({"name": "backup-disk-data"}, None), (None, "not_found")],
        )
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch.object(
            mod.time, "sleep"
        ), mock.patch("sys.stdout", buf):
            code = mod.main()
        self.assertEqual(code, 0)
        self.assertIn("Deleted backup instance backup-disk-data.", buf.getvalue())

    def test_delete_failure_exits_one_when_instance_remains(self):
        fake_az = self._cleanup_az(
            "failed",
            [({"name": "backup-disk-data"}, None), ({"name": "backup-disk-data"}, None)],
        )
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch.object(
            mod, "DELETE_TIMEOUT", 0
        ), mock.patch.object(mod.time, "sleep"), mock.patch("sys.stdout", buf):
            code = mod.main()
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Could not delete backup instance backup-disk-data.", output)
        self.assertNotIn("Deleted backup instance backup-disk-data.", output)


if __name__ == "__main__":
    unittest.main()
