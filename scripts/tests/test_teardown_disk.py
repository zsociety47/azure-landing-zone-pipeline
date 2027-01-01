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

OS_DISK = "vm-disk_OsDisk_1_example"
VM_BODY = {"storageProfile": {"osDisk": {"name": OS_DISK}}}


def _group(args):
    if "-g" in args:
        return args[args.index("-g") + 1]
    return None


class TeardownDiskTest(unittest.TestCase):
    def _vm_gone(self, args):
        if args[:2] == ("vm", "show"):
            return None, "not_found"
        if args[:2] == ("disk", "list") and _group(args) == mod.GROUP:
            return [], None
        return None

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
            gone = self._vm_gone(args)
            if gone is not None:
                return gone
            return None, "failed"

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("No backup vault to clean.", output)
        self.assertIn("No vm-disk to remove.", output)
        self.assertIn("No OS disk to remove.", output)

    def test_other_vault_failure_exits_one(self):
        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            if args[:3] == ("dataprotection", "backup-vault", "show"):
                return None, "failed"
            return [], None

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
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
            code = mod.main([])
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
            gone = self._vm_gone(args)
            if gone is not None:
                return gone
            return None, "failed"

        return fake_az

    def test_delete_cli_failure_succeeds_when_instance_is_gone(self):
        fake_az = self._cleanup_az("failed", [(None, "not_found")])
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Stop protection refused or failed for backup-disk-data.", output)
        self.assertIn("Deleted backup instance backup-disk-data.", output)
        self.assertNotIn("Could not delete backup instance backup-disk-data.", output)

    def test_delete_not_found_counts_as_done(self):
        fake_az = self._cleanup_az("not_found", [])
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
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
            code = mod.main([])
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
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Could not delete backup instance backup-disk-data.", output)
        self.assertNotIn("Deleted backup instance backup-disk-data.", output)

    def _vault_gone_then_vm(self, vm_show, disk_list=None, vm_delete=None, os_show=None):
        state = {"vm": vm_show, "os": os_show, "deleted_vm": False, "deleted_os": False}

        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            if args[:3] == ("dataprotection", "backup-vault", "show"):
                return None, "not_found"
            if args[:2] == ("snapshot", "list"):
                return [], None
            if args[:2] == ("disk", "list") and _group(args) == mod.COPIES:
                return [], None
            if args[:2] == ("disk", "list") and _group(args) == mod.GROUP:
                if disk_list is not None:
                    return disk_list
                if state["deleted_os"]:
                    return [], None
                return [{"name": OS_DISK}, {"name": "disk-data"}], None
            if args[:2] == ("disk", "show") and args[-1] == mod.RESTORED:
                return None, "not_found"
            if args[:2] == ("vm", "show"):
                return state["vm"]
            if args[:2] == ("vm", "delete"):
                state["deleted_vm"] = True
                if vm_delete is not None:
                    return vm_delete
                state["vm"] = (None, "not_found")
                return {}, None
            if args[:2] == ("disk", "show") and args[-1] == OS_DISK:
                if state["os"] is not None:
                    return state["os"]
                if state["deleted_os"]:
                    return None, "not_found"
                return {"name": OS_DISK}, None
            if args[:2] == ("disk", "delete") and args[args.index("-n") + 1] == OS_DISK:
                state["deleted_os"] = True
                state["os"] = (None, "not_found")
                return {}, None
            if args[:2] == ("disk", "delete"):
                raise AssertionError(f"unexpected disk delete: {args}")
            return None, "failed"

        return fake_az, state

    def test_vault_gone_still_deletes_vm_and_os_disk(self):
        fake_az, state = self._vault_gone_then_vm((VM_BODY, None))
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertTrue(state["deleted_vm"])
        self.assertTrue(state["deleted_os"])
        self.assertIn("No backup vault to clean.", output)
        self.assertIn("Deleted vm-disk.", output)
        self.assertIn("Deleted the OS disk.", output)
        self.assertNotIn(OS_DISK, output)
        self.assertNotIn("disk-data", output)

    def test_vm_already_gone_deletes_leftover_os_disk(self):
        fake_az, state = self._vault_gone_then_vm(
            (None, "not_found"),
            disk_list=([{"name": OS_DISK}, {"name": "disk-data"}], None),
        )
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertFalse(state["deleted_vm"])
        self.assertTrue(state["deleted_os"])
        self.assertIn("No vm-disk to remove.", output)
        self.assertIn("Deleted the OS disk.", output)
        self.assertNotIn(OS_DISK, output)

    def test_vm_delete_cli_failure_succeeds_when_vm_is_gone(self):
        fake_az, state = self._vault_gone_then_vm((VM_BODY, None), vm_delete=(None, "failed"))
        # After a failed delete, the next show must say not found.
        original = fake_az

        def wrapped(*args, timeout=mod.READ_TIMEOUT):
            if args[:2] == ("vm", "delete"):
                state["deleted_vm"] = True
                state["vm"] = (None, "not_found")
                return None, "failed"
            return original(*args, timeout=timeout)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=wrapped), mock.patch("sys.stdout", buf):
            code = mod.main([])
        self.assertEqual(code, 0)
        self.assertIn("Deleted vm-disk.", buf.getvalue())

    def test_vm_delete_failure_exits_one_when_vm_remains(self):
        fake_az, state = self._vault_gone_then_vm((VM_BODY, None), vm_delete=(None, "failed"))
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch.object(
            mod, "DELETE_TIMEOUT", 0
        ), mock.patch.object(mod.time, "sleep"), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Could not delete vm-disk.", output)
        self.assertFalse(state["deleted_os"])

    def test_vm_read_failure_is_not_treated_as_missing(self):
        fake_az, _ = self._vault_gone_then_vm((None, "failed"))
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Could not read vm-disk.", output)
        self.assertNotIn("No vm-disk to remove.", output)

    def test_vm_timeout_is_not_treated_as_missing(self):
        fake_az, _ = self._vault_gone_then_vm((None, "timeout"))
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        self.assertEqual(code, 1)
        self.assertNotIn("No vm-disk to remove.", buf.getvalue())

    def test_os_disk_delete_failure_exits_one_when_disk_remains(self):
        fake_az, state = self._vault_gone_then_vm((VM_BODY, None), os_show=({"name": OS_DISK}, None))

        def wrapped(*args, timeout=mod.READ_TIMEOUT):
            if args[:2] == ("disk", "delete") and args[args.index("-n") + 1] == OS_DISK:
                state["deleted_os"] = True
                return None, "failed"
            return fake_az(*args, timeout=timeout)

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=wrapped), mock.patch.object(
            mod, "DELETE_TIMEOUT", 0
        ), mock.patch.object(mod.time, "sleep"), mock.patch("sys.stdout", buf):
            code = mod.main([])
        output = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("Could not delete the OS disk.", output)
        self.assertNotIn("Deleted the OS disk.", output)

    def test_more_than_one_leftover_os_disk_exits_one(self):
        fake_az, _ = self._vault_gone_then_vm(
            (None, "not_found"),
            disk_list=([{"name": OS_DISK}, {"name": "vm-disk_OsDisk_2_example"}], None),
        )
        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main([])
        self.assertEqual(code, 1)
        self.assertIn("More than one leftover OS disk.", buf.getvalue())

    def test_dry_run_prints_vm_and_os_disk_and_leaves_data_disk(self):
        calls = []

        def fake_az(*args, timeout=mod.READ_TIMEOUT):
            calls.append(args)
            if args[:2] == ("vm", "show"):
                return VM_BODY, None
            return None, "failed"

        buf = io.StringIO()
        with mock.patch.object(mod, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            code = mod.main(["--dry-run"])
        output = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Would delete vm-disk.", output)
        self.assertIn("Would delete the OS disk.", output)
        self.assertIn("Would leave disk-data.", output)
        self.assertNotIn(OS_DISK, output)
        self.assertTrue(all(call[:2] != ("vm", "delete") for call in calls))
        self.assertTrue(all(call[:2] != ("disk", "delete") for call in calls))


if __name__ == "__main__":
    unittest.main()
