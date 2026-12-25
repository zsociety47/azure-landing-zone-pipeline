#!/usr/bin/env python3
"""Upload nine made-up files and write a SHA-256 manifest.

Run by hand after the storage account exists and after Storage Blob Data
Contributor is granted on that one account. Uses identity sign-in only.
Side effects: writes blobs and a local manifest. Does not print keys or ids.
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
PREFIXES = ("documents", "database-exports", "application-files")
MANIFEST = pathlib.Path(__file__).resolve().parent.parent / "backup-manifest.json"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def upload(local_path, blob_name):
    run = subprocess.run(
        [
            "az", "storage", "blob", "upload",
            "--account-name", ACCOUNT,
            "--container-name", CONTAINER,
            "--name", blob_name,
            "--file", str(local_path),
            "--auth-mode", "login",
            "--overwrite", "true",
            "-o", "none",
        ],
        capture_output=True,
        text=True,
    )
    return run.returncode == 0


def main():
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        for prefix in PREFIXES:
            for index in range(1, 4):
                blob_name = f"{prefix}/sample-{index}.txt"
                body = f"made-up {prefix} file {index}\n".encode()
                local = tmp_path / f"{prefix}-{index}.txt"
                local.write_bytes(body)
                if not upload(local, blob_name):
                    print(f"upload failed: {blob_name}")
                    return 1
                rows.append({"name": blob_name, "sha256": sha256_bytes(body)})
                print(f"uploaded {blob_name}")
    MANIFEST.write_text(json.dumps({"files": rows}, indent=2) + "\n")
    print(f"manifest {MANIFEST.name}: {len(rows)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
