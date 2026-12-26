#!/usr/bin/env python3
"""Zip the uptime function and publish it. Prints no secrets.

Needs: az signed in as the apply identity, function app already created.
Python Flex Consumption needs a remote build. After publish, the app
must list uptime_check.

The AzureRM provider can add AzureWebJobsStorage with an empty account
key. That exact setting is deleted before publish. Identity settings
named AzureWebJobsStorage__* stay.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "infra/labs/uptime/src"
GROUP = "rg-uptime-zeon01"
APP = "func-uptime-zeon01"
FUNCTION_NAME = "uptime_check"
STORAGE_KEY_SETTING = "AzureWebJobsStorage"

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
ARM_SUB = re.compile(r"/subscriptions/[^/\s\"']+")
JWT = re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")
BEARER = re.compile(r"(?i)(bearer\s+)\S+")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def redact(text):
    text = ANSI.sub("", text)
    text = ARM_SUB.sub("/subscriptions/[redacted]", text)
    text = GUID.sub("[redacted]", text)
    text = EMAIL.sub("[redacted]", text)
    text = JWT.sub("[redacted]", text)
    text = BEARER.sub(r"\1[redacted]", text)
    return text


def run_az(args):
    return subprocess.run(["az", *args], capture_output=True, text=True)


def fail_with_az(prefix, run):
    detail = (run.stderr or run.stdout or "").strip() or "no az error text"
    sys.exit(f"{prefix}\n{redact(detail)}")


def setting_names():
    listed = run_az(
        [
            "functionapp", "config", "appsettings", "list",
            "--resource-group", GROUP,
            "--name", APP,
            "--query", "[].name",
            "-o", "json",
        ]
    )
    if listed.returncode != 0:
        fail_with_az("uptime function setting names unreadable", listed)
    try:
        names = json.loads(listed.stdout or "[]")
    except json.JSONDecodeError:
        sys.exit("uptime function setting names were unreadable")
    if not isinstance(names, list):
        sys.exit("uptime function setting names were unreadable")
    return [str(name) for name in names]


def remove_empty_storage_key_setting():
    deleted = run_az(
        [
            "functionapp", "config", "appsettings", "delete",
            "--resource-group", GROUP,
            "--name", APP,
            "--setting-names", STORAGE_KEY_SETTING,
            "-o", "none",
        ]
    )
    names = setting_names()
    if STORAGE_KEY_SETTING in names:
        if deleted.returncode != 0:
            fail_with_az("uptime function storage key setting delete failed", deleted)
        sys.exit("AzureWebJobsStorage is still present on the function app")
    print("AzureWebJobsStorage absent")


def sync_triggers():
    shown = run_az(
        [
            "functionapp", "show",
            "--resource-group", GROUP,
            "--name", APP,
            "-o", "json",
        ]
    )
    if shown.returncode != 0:
        fail_with_az("uptime function show failed", shown)
    try:
        app_id = str((json.loads(shown.stdout or "{}") or {}).get("id") or "")
    except json.JSONDecodeError:
        sys.exit("uptime function show was unreadable")
    if not app_id:
        sys.exit("uptime function id was missing")
    synced = run_az(
        [
            "rest",
            "--method", "post",
            "--url", f"{app_id}/syncfunctiontriggers?api-version=2016-08-01",
        ]
    )
    if synced.returncode != 0:
        fail_with_az("uptime function trigger sync failed", synced)
    print("uptime triggers synced")


def main():
    if not SOURCE.is_dir():
        sys.exit("uptime function source is missing")
    remove_empty_storage_key_setting()
    with tempfile.TemporaryDirectory() as folder:
        package = pathlib.Path(folder) / "uptime.zip"
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in SOURCE.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts:
                    archive.write(path, path.relative_to(SOURCE).as_posix())
        run = run_az(
            [
                "functionapp", "deployment", "source", "config-zip",
                "--resource-group", GROUP,
                "--name", APP,
                "--src", str(package),
                "--build-remote", "true",
            ]
        )
        if run.returncode != 0:
            fail_with_az("uptime function publish failed", run)

    listed = run_az(
        [
            "functionapp", "function", "list",
            "--resource-group", GROUP,
            "--name", APP,
            "-o", "json",
        ]
    )
    if listed.returncode != 0:
        fail_with_az("uptime function list failed", listed)
    try:
        functions = json.loads(listed.stdout or "[]")
    except json.JSONDecodeError:
        sys.exit("uptime function list was unreadable")
    names = [str(item.get("name") or "") for item in functions]
    if not any(name == FUNCTION_NAME or name.endswith("/" + FUNCTION_NAME) for name in names):
        sys.exit("uptime_check is not listed on the function app")
    print("uptime function published")
    print("uptime_check listed")
    sync_triggers()
    return 0


if __name__ == "__main__":
    sys.exit(main())
