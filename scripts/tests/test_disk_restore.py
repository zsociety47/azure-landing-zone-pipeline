#!/usr/bin/env python3
"""Unit tests for the disk restore script. No Azure calls."""
import importlib.util
import io
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


restore = load("test-disk-restore")
SOURCE = (ROOT / "scripts/test-disk-restore.py").read_text()


class FakeAzure:
    def __init__(self):
        self.instance = True
        self.protection = "ProtectionConfigured"
        self.restored = False
        self.attached = ["disk-data"]
        self.calls = []

    def az(self, *args, timeout=restore.READ_TIMEOUT):
        self.calls.append(args)
        if args[:2] == ("account", "show"):
            return {"id": "sub", "name": "proof"}
        if args[:2] == ("vm", "show"):
            return {
                "name": "vm-disk",
                "location": "eastus",
                "zones": None,
                "storageProfile": {"dataDisks": [{"name": name, "lun": 0} for name in self.attached]},
            }
        if args[:2] == ("disk", "show") and args[-1] == "disk-data":
            return {"name": "disk-data", "zones": None, "location": "eastus"}
        if args[:2] == ("disk", "show") and args[-1] == "disk-restored":
            return {"name": "disk-restored", "zones": None} if self.restored else None
        if args[:3] == ("dataprotection", "backup-vault", "show"):
            return {"name": "bvault-disk"}
        if args[:3] == ("dataprotection", "backup-instance", "show"):
            if not self.instance:
                return None
            return {"name": "backup-disk-data", "properties": {"currentProtectionState": self.protection}}
        return None

    def az_ok(self, *args, timeout=restore.READ_TIMEOUT):
        self.calls.append(args)
        return True, {}


class DiskRestoreTest(unittest.TestCase):
    def test_script_declares_dry_run_and_cleanup(self):
        self.assertIn("--dry-run", SOURCE)
        self.assertIn("disk-restored", SOURCE)
        self.assertIn("restore_to_original", SOURCE)
        self.assertIn("ProtectionConfigured", SOURCE)
        self.assertNotIn("force a failed backup", SOURCE)

    def test_fingerprints_are_stable_sha256(self):
        prints = restore.expected_fingerprints()
        self.assertEqual(set(prints), {"keep.txt", "overwrite.txt", "delete.txt"})
        for value in prints.values():
            self.assertEqual(len(value), 64)

    def test_dry_run_changes_nothing(self):
        fake = FakeAzure()
        buf = io.StringIO()
        with mock.patch.object(restore, "az", side_effect=fake.az), mock.patch.object(
            restore, "az_ok", side_effect=fake.az_ok
        ), mock.patch.object(restore, "run_command") as run_command, mock.patch("sys.stdout", buf):
            code = restore.main(["--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("dry-run: changed nothing", buf.getvalue())
        run_command.assert_not_called()
        write_calls = [call for call in fake.calls if call[:2] in (("vm", "disk"), ("vm", "run-command"))]
        self.assertEqual(write_calls, [])
        backup_calls = [call for call in fake.calls if "adhoc-backup" in call or "restore" in call]
        self.assertEqual(backup_calls, [])

    def test_dry_run_fails_closed_when_instance_missing(self):
        fake = FakeAzure()
        fake.instance = False
        buf = io.StringIO()
        with mock.patch.object(restore, "az", side_effect=fake.az), mock.patch("sys.stdout", buf):
            code = restore.main(["--dry-run"])
        self.assertEqual(code, 1)
        self.assertIn("backup-disk-data is missing", buf.getvalue())

    def test_dry_run_fails_when_restored_disk_already_exists(self):
        fake = FakeAzure()
        fake.restored = True
        buf = io.StringIO()
        with mock.patch.object(restore, "az", side_effect=fake.az), mock.patch("sys.stdout", buf):
            code = restore.main(["--dry-run"])
        self.assertEqual(code, 1)
        self.assertIn("disk-restored already exists", buf.getvalue())

    def test_cleanup_reattaches_disk_data(self):
        fake = FakeAzure()
        fake.attached = ["disk-restored"]
        fake.restored = True

        def az_ok(*args, timeout=restore.READ_TIMEOUT):
            fake.calls.append(args)
            if args[:3] == ("vm", "disk", "detach"):
                fake.attached = []
            if args[:3] == ("vm", "disk", "attach"):
                fake.attached = ["disk-data"]
            return True, {}

        buf = io.StringIO()
        with mock.patch.object(restore, "az", side_effect=fake.az), mock.patch.object(
            restore, "az_ok", side_effect=az_ok
        ), mock.patch.object(restore, "run_command", return_value="UNMOUNTED"), mock.patch("sys.stdout", buf):
            ok = restore.restore_to_original()
        self.assertTrue(ok)
        self.assertEqual(fake.attached, ["disk-data"])


if __name__ == "__main__":
    unittest.main()
