#!/usr/bin/env python3
"""Zip the inventory function and web app and publish them. Prints no secrets.

Needs: az signed in as the apply identity, apps already created.
Python Flex Consumption needs a remote build. After publish, the
function app must list stock_sale and restock_email_daily.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FUNCTION_SOURCE = ROOT / "infra/labs/inventory/src"
WEB_SOURCE = ROOT / "infra/labs/inventory/web"
GROUP = "rg-inventory-zeon01"
FUNCTION = "func-inventory-zeon01"
WEB = "app-inventory-zeon01"
FUNCTION_NAMES = ("stock_sale", "restock_email_daily")
STORAGE_KEY_SETTINGS = (
    "AzureWebJobsStorage",
    "DEPLOYMENT_STORAGE_CONNECTION_STRING",
)

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
GUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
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
            "--name", FUNCTION,
            "--query", "[].name",
            "-o", "json",
        ]
    )
    if listed.returncode != 0:
        fail_with_az("inventory function setting names unreadable", listed)
    try:
        names = json.loads(listed.stdout or "[]")
    except json.JSONDecodeError:
        sys.exit("inventory function setting names were unreadable")
    if not isinstance(names, list):
        sys.exit("inventory function setting names were unreadable")
    return [str(name) for name in names]


def remaining_storage_key_settings(names):
    return [name for name in STORAGE_KEY_SETTINGS if name in names]


def remove_empty_storage_key_settings():
    deleted = run_az(
        [
            "functionapp", "config", "appsettings", "delete",
            "--resource-group", GROUP,
            "--name", FUNCTION,
            "--setting-names", *STORAGE_KEY_SETTINGS,
            "-o", "none",
        ]
    )
    leftover = remaining_storage_key_settings(setting_names())
    if leftover:
        if deleted.returncode != 0:
            fail_with_az("inventory function storage key setting delete failed", deleted)
        sys.exit(f"{' and '.join(leftover)} still present on the function app")
    for name in STORAGE_KEY_SETTINGS:
        print(f"{name} absent")


def zip_folder(source, package):
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in source.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, path.relative_to(source).as_posix())


def publish_function():
    if not FUNCTION_SOURCE.is_dir():
        sys.exit("inventory function source is missing")
    remove_empty_storage_key_settings()
    with tempfile.TemporaryDirectory() as folder:
        package = pathlib.Path(folder) / "inventory-function.zip"
        zip_folder(FUNCTION_SOURCE, package)
        run = run_az(
            [
                "functionapp", "deployment", "source", "config-zip",
                "--resource-group", GROUP,
                "--name", FUNCTION,
                "--src", str(package),
                "--build-remote", "true",
            ]
        )
        if run.returncode != 0:
            fail_with_az("inventory function publish failed", run)
    listed = run_az(
        [
            "functionapp", "function", "list",
            "--resource-group", GROUP,
            "--name", FUNCTION,
            "-o", "json",
        ]
    )
    if listed.returncode != 0:
        fail_with_az("inventory function list failed", listed)
    try:
        functions = json.loads(listed.stdout or "[]")
    except json.JSONDecodeError:
        sys.exit("inventory function list was unreadable")
    names = [str(item.get("name") or "") for item in functions]
    for wanted in FUNCTION_NAMES:
        if not any(name == wanted or name.endswith("/" + wanted) for name in names):
            sys.exit(f"{wanted} is not listed on the function app")
        print(f"{wanted} listed")
    print("inventory function published")


def publish_web():
    if not WEB_SOURCE.is_dir():
        sys.exit("inventory web source is missing")
    with tempfile.TemporaryDirectory() as folder:
        package = pathlib.Path(folder) / "inventory-web.zip"
        zip_folder(WEB_SOURCE, package)
        run = run_az(
            [
                "webapp", "deploy",
                "--resource-group", GROUP,
                "--name", WEB,
                "--src-path", str(package),
                "--type", "zip",
            ]
        )
        if run.returncode != 0:
            fail_with_az("inventory web publish failed", run)
    print("inventory web published")


def main():
    publish_function()
    publish_web()
    return 0


if __name__ == "__main__":
    sys.exit(main())
