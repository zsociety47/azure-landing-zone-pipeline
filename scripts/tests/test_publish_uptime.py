#!/usr/bin/env python3
"""Publish-script tests with a faked Azure CLI. No Azure calls."""
import importlib.util
import json
import pathlib
import unittest
from types import SimpleNamespace
from unittest import mock

PATH = pathlib.Path(__file__).resolve().parents[1] / "publish-uptime.py"
SPEC = importlib.util.spec_from_file_location("publish_uptime", PATH)
publish = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publish)


def az_ok(stdout=""):
    return SimpleNamespace(returncode=0, stdout=stdout, stderr="")


def az_fail(stderr="delete failed"):
    return SimpleNamespace(returncode=1, stdout="", stderr=stderr)


class FakeAz:
    def __init__(self, names_after_delete=None, delete_fails=False, still_present=False):
        self.calls = []
        self.names = [
            "AzureWebJobsStorage",
            "AzureWebJobsStorage__accountName",
            "AzureWebJobsStorage__clientId",
            "AzureWebJobsStorage__credential",
            "AzureWebJobsStorage__blobServiceUri",
        ]
        self.names_after_delete = names_after_delete
        self.delete_fails = delete_fails
        self.still_present = still_present

    def __call__(self, args):
        self.calls.append(list(args))
        if args[:4] == ["functionapp", "config", "appsettings", "delete"]:
            if self.delete_fails:
                return az_fail("storage key setting delete failed")
            if not self.still_present:
                self.names = [name for name in self.names if name != "AzureWebJobsStorage"]
            return az_ok()
        if args[:4] == ["functionapp", "config", "appsettings", "list"]:
            names = self.names_after_delete if self.names_after_delete is not None else self.names
            return az_ok(json.dumps(names))
        if args[:4] == ["functionapp", "deployment", "source", "config-zip"]:
            return az_ok()
        if args[:3] == ["functionapp", "function", "list"]:
            return az_ok(json.dumps([{"name": "func-uptime-zeon01/uptime_check"}]))
        if args[:2] == ["functionapp", "show"]:
            return az_ok(json.dumps({"id": "/subscriptions/placeholder/resourceGroups/rg/providers/Microsoft.Web/sites/func"}))
        if args[:1] == ["rest"]:
            return az_ok()
        return az_fail("unexpected az call")


class PublishUptimeTest(unittest.TestCase):
    def test_delete_happens_before_config_zip(self):
        fake = FakeAz()
        with mock.patch.object(publish, "run_az", fake):
            self.assertEqual(publish.main(), 0)
        kinds = []
        for args in fake.calls:
            if args[:4] == ["functionapp", "config", "appsettings", "delete"]:
                kinds.append("delete")
            if args[:4] == ["functionapp", "deployment", "source", "config-zip"]:
                kinds.append("config-zip")
        self.assertEqual(kinds, ["delete", "config-zip"])

    def test_identity_storage_settings_are_never_deleted(self):
        fake = FakeAz()
        with mock.patch.object(publish, "run_az", fake):
            publish.main()
        deleted = [
            args[args.index("--setting-names") + 1]
            for args in fake.calls
            if args[:4] == ["functionapp", "config", "appsettings", "delete"]
        ]
        self.assertEqual(deleted, ["AzureWebJobsStorage"])
        for name in deleted:
            self.assertNotIn("__", name)

    def test_delete_failure_stops_publish(self):
        fake = FakeAz(delete_fails=True, still_present=True)
        with mock.patch.object(publish, "run_az", fake):
            with self.assertRaises(SystemExit) as raised:
                publish.main()
        self.assertIn("storage key setting delete failed", str(raised.exception))
        self.assertFalse(
            any(args[:4] == ["functionapp", "deployment", "source", "config-zip"] for args in fake.calls)
        )

    def test_already_absent_setting_still_publishes(self):
        fake = FakeAz()
        fake.names = [name for name in fake.names if name != "AzureWebJobsStorage"]
        with mock.patch.object(publish, "run_az", fake):
            self.assertEqual(publish.main(), 0)
        self.assertTrue(
            any(args[:4] == ["functionapp", "deployment", "source", "config-zip"] for args in fake.calls)
        )


if __name__ == "__main__":
    unittest.main()
