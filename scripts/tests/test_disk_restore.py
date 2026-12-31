#!/usr/bin/env python3
"""Unit tests for the disk restore script. No Azure calls."""
import importlib.util
import io
import os
import pathlib
import stat
import subprocess
import tempfile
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


def job(name, operation, status, user_triggered=None, category=None):
    props = {"operation": operation, "status": status}
    if user_triggered is not None:
        props["isUserTriggered"] = user_triggered
    if category is not None:
        props["operationCategory"] = category
    return {"name": name, "properties": props}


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
        ), mock.patch.object(restore, "run_command", return_value="UNMOUNTED\nOK\n"), mock.patch("sys.stdout", buf):
            ok = restore.restore_to_original()
        self.assertTrue(ok)
        self.assertEqual(fake.attached, ["disk-data"])

    def test_cleanup_does_not_detach_unless_unmount_reports_ok(self):
        fake = FakeAzure()
        fake.attached = ["disk-restored"]
        fake.restored = True
        buf = io.StringIO()
        with mock.patch.object(restore, "az", side_effect=fake.az), mock.patch.object(
            restore, "az_ok", side_effect=fake.az_ok
        ), mock.patch.object(restore, "run_command", return_value=None), mock.patch("sys.stdout", buf):
            ok = restore.restore_to_original()
        self.assertFalse(ok)
        self.assertEqual(fake.attached, ["disk-restored"])
        self.assertIn("unmount did not report OK", buf.getvalue())
        detach_calls = [call for call in fake.calls if call[:3] == ("vm", "disk", "detach")]
        self.assertEqual(detach_calls, [])

    def test_disk_path_uses_nvme_lun_and_refuses_unsafe_format(self):
        self.assertEqual(restore.LUN_PATH, "/dev/disk/azure/data/by-lun/0")
        self.assertIn(restore.LUN_PATH, restore.MOUNT_AND_WRITE)
        self.assertNotIn("/dev/disk/azure/scsi1/lun0", restore.MOUNT_AND_WRITE)
        self.assertIn('SIZE" != "4G"', restore.DISK_GUARD)
        self.assertIn("HAS_PARTITIONS", restore.DISK_GUARD)
        self.assertIn("IS_OS_DISK", restore.DISK_GUARD)
        self.assertIn("MOUNTED_ELSEWHERE", restore.DISK_GUARD)
        self.assertIn("echo MOUNTED; exit 1", restore.MOUNT_AND_WRITE)
        self.assertIn("mkfs.ext4", restore.MOUNT_AND_WRITE)

    def test_backup_wait_uses_own_job_and_newer_recovery_point(self):
        hourly = job("hourly-1", "Backup", "Completed", user_triggered=False, category="Backup")
        adhoc = job("adhoc-1", "Backup", "InProgress", user_triggered=True, category="Backup")
        self.assertFalse(restore.is_ondemand_backup(hourly))
        self.assertTrue(restore.is_ondemand_backup(adhoc))
        self.assertFalse(restore.is_ondemand_backup(job("sched-2", "ScheduledBackup", "Completed")))

        jobs = [hourly]
        with mock.patch.object(restore, "list_jobs", side_effect=lambda: list(jobs)):
            self.assertIsNone(restore.new_job_id({"hourly-1"}, "backup"))
            jobs.append(adhoc)
            self.assertEqual(restore.new_job_id({"hourly-1"}, "backup"), "adhoc-1")

        statuses = ["InProgress", "Completed"]

        def find_job(job_id):
            self.assertEqual(job_id, "adhoc-1")
            return job("adhoc-1", "Backup", statuses.pop(0), user_triggered=True)

        with mock.patch.object(restore, "find_job", side_effect=find_job), mock.patch.object(
            restore.time, "sleep"
        ):
            ok, status = restore.wait_for_job("adhoc-1", 30)
        self.assertTrue(ok)
        self.assertEqual(status, "Completed")

        points = [
            {"name": "old", "properties": {"recoveryPointId": "old", "recoveryPointTime": "2026-12-31T21:00:00.0000000Z"}},
            {"name": "new", "properties": {"recoveryPointId": "new", "recoveryPointTime": "2026-12-31T22:10:00.1234567+00:00"}},
        ]
        with mock.patch.object(restore, "az", return_value=points):
            chosen = restore.recovery_point_after("2026-12-31T22:00:00Z")
        self.assertEqual(restore.recovery_point_id(chosen), "new")
        with mock.patch.object(restore, "az", return_value=points[:1]):
            self.assertIsNone(restore.recovery_point_after("2026-12-31T22:00:00Z"))

    def test_restore_wait_uses_own_job_before_looking_for_disk(self):
        hourly = job("hourly-2", "Backup", "Completed", user_triggered=False, category="Backup")
        restore_job = job("restore-1", "Restore", "InProgress", category="Restore")
        self.assertTrue(restore.is_restore_job(restore_job))
        self.assertFalse(restore.is_restore_job(hourly))

        jobs = [hourly]
        with mock.patch.object(restore, "list_jobs", side_effect=lambda: list(jobs)):
            self.assertIsNone(restore.new_job_id({"hourly-2"}, "restore"))
            jobs.append(restore_job)
            self.assertEqual(restore.new_job_id({"hourly-2"}, "restore"), "restore-1")

        statuses = ["InProgress", "Completed"]

        def find_job(job_id):
            self.assertEqual(job_id, "restore-1")
            return job("restore-1", "Restore", statuses.pop(0), category="Restore")

        with mock.patch.object(restore, "find_job", side_effect=find_job), mock.patch.object(
            restore.time, "sleep"
        ):
            ok, status = restore.wait_for_job("restore-1", 30)
        self.assertTrue(ok)
        self.assertEqual(status, "Completed")

        live = SOURCE.split("def live_run", 1)[1]
        self.assertIn("wait_for_job(restore_job_id", live)
        self.assertLess(
            live.find("wait_for_job(restore_job_id"),
            live.find('az("disk", "show", "-g", GROUP, "-n", RESTORED)'),
        )
        self.assertIn("restore_finished - restore_started", live)
        self.assertIn("--no-wait", live)

    def test_wait_for_job_ignores_other_completed_jobs(self):
        def find_job(job_id):
            if job_id == "adhoc-1":
                return job("adhoc-1", "Backup", "InProgress", user_triggered=True)
            return job("hourly-1", "Backup", "Completed", user_triggered=False)

        with mock.patch.object(restore, "find_job", side_effect=find_job), mock.patch.object(
            restore.time, "sleep"
        ), mock.patch.object(restore.time, "time", side_effect=[0, 0, 31]):
            ok, status = restore.wait_for_job("adhoc-1", 30)
        self.assertFalse(ok)
        self.assertEqual(status, "InProgress")

    def test_guest_wrappers_reach_bash_when_started_by_dash(self):
        self.assertTrue(pathlib.Path("/bin/dash").exists())
        self.assertTrue(pathlib.Path("/bin/bash").exists())
        proof = "set -euo pipefail\necho \"$BASH_VERSION\"\n"
        wrappers = [restore.bash_wrapper(script) for script in restore.GUEST_SCRIPTS]
        wrappers.append(restore.bash_wrapper(proof))
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = pathlib.Path(tmp) / "bin"
            stub_dir.mkdir()
            for name in (
                "sudo", "lsblk", "readlink", "blkid", "mkdir", "mount",
                "mountpoint", "tee", "sha256sum", "umount", "sync", "mkfs.ext4",
            ):
                stub = stub_dir / name
                stub.write_text("#!/bin/bash\nexit 0\n")
                stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
            env = os.environ.copy()
            env["PATH"] = f"{stub_dir}:{env.get('PATH', '')}"
            for wrapper in wrappers:
                self.assertTrue(wrapper.startswith("bash <<'DISK_RESTORE_GUEST'\n"))
                run = subprocess.run(
                    ["/bin/dash", "-c", wrapper],
                    capture_output=True,
                    text=True,
                    env=env,
                )
                combined = (run.stdout or "") + (run.stderr or "")
                self.assertNotIn("Illegal option -o pipefail", combined)
                self.assertNotIn("pipefail", run.stderr or "")
            proof_run = subprocess.run(
                ["/bin/dash", "-c", restore.bash_wrapper(proof)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proof_run.returncode, 0)
        self.assertRegex(proof_run.stdout, r"[0-9]+\.[0-9]+")
        self.assertIn("OK", proof_run.stdout.splitlines())

    def test_run_command_requires_ok_and_prints_stderr(self):
        message = {
            "value": [{
                "message": "Enable succeeded:\n[stdout]\n\n[stderr]\nIllegal option -o pipefail\n"
            }]
        }
        buf = io.StringIO()
        with mock.patch.object(restore, "az", return_value=message), mock.patch("sys.stdout", buf):
            text = restore.run_command("set -euo pipefail\necho hi\n")
        self.assertIsNone(text)
        self.assertIn("FAIL  guest stderr:", buf.getvalue())
        self.assertIn("Illegal option -o pipefail", buf.getvalue())

        ok_message = {
            "value": [{
                "message": "Enable succeeded:\n[stdout]\n5.2.21(1)-release\nOK\n[stderr]\n"
            }]
        }
        with mock.patch.object(restore, "az", return_value=ok_message):
            text = restore.run_command("set -euo pipefail\necho \"$BASH_VERSION\"\n")
        self.assertTrue(restore.guest_ok(text))
        self.assertIn("5.2.21", text)


if __name__ == "__main__":
    unittest.main()
