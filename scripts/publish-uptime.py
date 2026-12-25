#!/usr/bin/env python3
"""Zip the uptime function and publish it. Prints no secrets.

Needs: az signed in as the apply identity, function app already created.
"""
import pathlib
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "infra/labs/uptime/src"
GROUP = "rg-uptime-zeon01"
APP = "func-uptime-zeon01"


def main():
    if not SOURCE.is_dir():
        sys.exit("uptime function source is missing")
    with tempfile.TemporaryDirectory() as folder:
        package = pathlib.Path(folder) / "uptime.zip"
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in SOURCE.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts:
                    archive.write(path, path.relative_to(SOURCE).as_posix())
        run = subprocess.run(
            [
                "az", "functionapp", "deployment", "source", "config-zip",
                "--resource-group", GROUP,
                "--name", APP,
                "--src", str(package),
            ],
            capture_output=True,
            text=True,
        )
        if run.returncode != 0:
            sys.exit("uptime function publish failed")
    print("uptime function published")
    return 0


if __name__ == "__main__":
    sys.exit(main())
