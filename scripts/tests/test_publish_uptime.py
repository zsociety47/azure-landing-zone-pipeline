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

IDENTITY_SETTINGS = [
    "AzureWebJobsStorage__accountName",
    "AzureWebJobsStorage__clientId",
    "AzureWebJobsStorage__credential",
    "AzureWebJobsStorage__blobServiceUri",
]
STORAGE_KEY_SETTINGS = [
    "AzureWebJobsStorage",
    "DEPLOYMENT_STORAGE_CONNECTION_STRING",
]


def az_ok(stdout=""):
    return SimpleNamespace(returncode=0, stdout=stdout, stderr="")


def az_fail(stderr="delete failed"):
    return SimpleNamespace(returncode=1, stdout="", stderr=stderr)


def deleted_setting_names(calls):
    names = []
    for args in calls:
        if args[:4] != ["functionapp", "config", "appsettings", "delete"]:
            continue
        index = args.index("--setting-names") + 1
        while index < len(args) and not str(args[index]).startswith("-"):
            names.append(args[index])
            index += 1
    return names


class FakeAz:
    def __init__(
        self,
        names_after_delete=None,
        delete_fails=False,
        still_present=False,
        names_after_publish=None,
    ):
        self.calls = []
        self.names = [
            "AzureWebJobsStorage",
            "DEPLOYMENT_STORAGE_CONNECTION_STRING",
            *IDENTITY_SETTINGS,
        ]
        self.names_after_delete = names_after_delete
        self.delete_fails = delete_fails
        self.still_present = still_present
        self.names_after_publish = names_after_publish
        self.published = False

    def __call__(self, args):
        self.calls.append(list(args))
        if args[:4] == ["functionapp", "config", "appsettings", "delete"]:
            if self.delete_fails:
                return az_fail("storage key setting delete failed")
            if not self.still_present:
                drop = set(deleted_setting_names([args]))
                self.names = [name for name in self.names if name not in drop]
            return az_ok()
        if args[:4] == ["functionapp", "config", "appsettings", "list"]:
            if self.published and self.names_after_publish is not None:
                names = self.names_after_publish
            elif self.names_after_delete is not None and not self.published:
                names = self.names_after_delete
            else:
                names = self.names
            return az_ok(json.dumps(names))
        if args[:4] == ["functionapp", "deployment", "source", "config-zip"]:
            self.published = True
            return az_ok()
        if args[:3] == ["functionapp", "function", "list"]:
            return az_ok(json.dumps([{"name": "func-uptime-zeon01/uptime_check"}]))
        if args[:2] == ["functionapp", "show"]:
            return az_ok(json.dumps({"id": "/subscriptions/placeholder/resourceGroups/rg/providers/Microsoft.Web/sites/func"}))
        if args[:1] == ["rest"]:
            return az_ok()
        return az_fail("unexpected az call")


class PublishUptimeTest(unittest.TestCase):
    def test_both_deletes_happen_before_config_zip(self):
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
        self.assertEqual(deleted_setting_names(fake.calls), STORAGE_KEY_SETTINGS)

    def test_identity_storage_settings_are_never_deleted(self):
        fake = FakeAz()
        with mock.patch.object(publish, "run_az", fake):
            publish.main()
        deleted = deleted_setting_names(fake.calls)
        self.assertEqual(deleted, STORAGE_KEY_SETTINGS)
        for name in deleted:
            self.assertNotIn("__", name)
        for name in IDENTITY_SETTINGS:
            self.assertIn(name, fake.names)

    def test_delete_failure_stops_publish(self):
        fake = FakeAz(delete_fails=True, still_present=True)
        with mock.patch.object(publish, "run_az", fake):
            with self.assertRaises(SystemExit) as raised:
                publish.main()
        self.assertIn("storage key setting delete failed", str(raised.exception))
        self.assertFalse(
            any(args[:4] == ["functionapp", "deployment", "source", "config-zip"] for args in fake.calls)
        )

    def test_azure_webjobs_storage_already_absent_still_publishes(self):
        fake = FakeAz()
        fake.names = [name for name in fake.names if name != "AzureWebJobsStorage"]
        with mock.patch.object(publish, "run_az", fake):
            self.assertEqual(publish.main(), 0)
        self.assertTrue(
            any(args[:4] == ["functionapp", "deployment", "source", "config-zip"] for args in fake.calls)
        )

    def test_deployment_storage_already_absent_still_publishes(self):
        fake = FakeAz()
        fake.names = [
            name for name in fake.names if name != "DEPLOYMENT_STORAGE_CONNECTION_STRING"
        ]
        with mock.patch.object(publish, "run_az", fake):
            self.assertEqual(publish.main(), 0)
        self.assertTrue(
            any(args[:4] == ["functionapp", "deployment", "source", "config-zip"] for args in fake.calls)
        )

    def test_name_coming_back_after_publish_stops(self):
        fake = FakeAz(
            names_after_publish=[
                "DEPLOYMENT_STORAGE_CONNECTION_STRING",
                *IDENTITY_SETTINGS,
            ]
        )
        with mock.patch.object(publish, "run_az", fake):
            with self.assertRaises(SystemExit) as raised:
                publish.main()
        self.assertIn("DEPLOYMENT_STORAGE_CONNECTION_STRING", str(raised.exception))
        self.assertIn("after publish", str(raised.exception))
        self.assertTrue(
            any(args[:4] == ["functionapp", "deployment", "source", "config-zip"] for args in fake.calls)
        )
        self.assertTrue(any(args[:1] == ["rest"] for args in fake.calls))

    def test_azure_webjobs_storage_coming_back_after_publish_stops(self):
        fake = FakeAz(
            names_after_publish=[
                "AzureWebJobsStorage",
                *IDENTITY_SETTINGS,
            ]
        )
        with mock.patch.object(publish, "run_az", fake):
            with self.assertRaises(SystemExit) as raised:
                publish.main()
        self.assertIn("AzureWebJobsStorage", str(raised.exception))
        self.assertIn("after publish", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
