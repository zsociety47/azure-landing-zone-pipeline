#!/usr/bin/env python3
"""Zip the uptime function and publish it. Prints no secrets.

Needs: az signed in as the apply identity, function app already created.
Python Flex Consumption needs a remote build. After publish, the app
must list uptime_check.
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


def main():
    if not SOURCE.is_dir():
        sys.exit("uptime function source is missing")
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
