#!/usr/bin/env python3
"""Compare live backup files with the SHA-256 manifest. Read only.

Needs: az signed in, identity access to the account, backup-manifest.json.
Output: numbered lines. Exit 0 if all 9 match, 1 otherwise.
Side effects: none. Does not print keys or ids.
"""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

SUFFIX = "zeon01"
ACCOUNT = f"stbackup{SUFFIX}"
CONTAINER = "files"
MANIFEST = pathlib.Path(__file__).resolve().parent.parent / "backup-manifest.json"

failed = False


def check(number, label, ok, found="nothing or not as declared"):
    global failed
    print(f"{number:02d}  {label}: " + ("PASS" if ok else f"FAIL (found {found})"))
    failed = failed or not ok


def download_hash(blob_name, dest):
    run = subprocess.run(
        [
            "az", "storage", "blob", "download",
            "--account-name", ACCOUNT,
            "--container-name", CONTAINER,
            "--name", blob_name,
            "--file", str(dest),
            "--auth-mode", "login",
            "-o", "none",
        ],
        capture_output=True,
        text=True,
    )
    if run.returncode != 0 or not dest.exists():
        return None
    return hashlib.sha256(dest.read_bytes()).hexdigest()


def main():
    global failed
    failed = False
    try:
        data = json.loads(MANIFEST.read_text())
    except (OSError, json.JSONDecodeError):
        sys.exit("SKIP all: backup-manifest.json is missing or unreadable.")
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, list) or len(files) != 9:
        check(1, "manifest lists 9 files", False, 0 if not isinstance(files, list) else len(files))
        return 1
    check(1, "manifest lists 9 files", True)

    matched = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        for index, item in enumerate(files, start=2):
            name = item.get("name")
            want = item.get("sha256")
            got = download_hash(name, tmp_path / f"file-{index}")
            ok = got == want
            matched += int(ok)
            check(index, f"{name} fingerprint matches", ok, "mismatch or missing")
    check(11, "9 of 9 fingerprints match", matched == 9, matched)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
