#!/usr/bin/env python3
"""Create inventory tables and a read-write user for uami-inventory.

The apply job signs in as the apply identity to add and remove a
temporary firewall rule, and as id-sqladmin-inventory to run SQL.
Safe to run twice. Prints no ids, emails, or tokens.

Modes:
  firewall-add     add a rule for this runner
  sql              schema and user, signed in as the SQL admin
  firewall-remove  delete the temporary rule
"""
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "scripts/inventory-schema.sql"
GROUP = "rg-inventory-zeon01"
SERVER = "sql-inventory-zeon02"
DATABASE = "sqldb-inventory"
RUNTIME_USER = "uami-inventory"
RULE_NAME = "pipeline-temp"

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


def runner_ip():
    with urllib.request.urlopen("https://api.ipify.org", timeout=20) as response:
        address = response.read().decode("utf-8").strip()
    if not re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", address):
        sys.exit("runner address was unreadable")
    return address


def add_temp_rule():
    address = runner_ip()
    created = run_az(
        [
            "sql", "server", "firewall-rule", "create",
            "--resource-group", GROUP,
            "--server", SERVER,
            "--name", RULE_NAME,
            "--start-ip-address", address,
            "--end-ip-address", address,
            "-o", "none",
        ]
    )
    if created.returncode != 0:
        fail_with_az("temporary firewall rule create failed", created)
    print("temporary firewall rule added")


def remove_temp_rule():
    deleted = run_az(
        [
            "sql", "server", "firewall-rule", "delete",
            "--resource-group", GROUP,
            "--server", SERVER,
            "--name", RULE_NAME,
            "-o", "none",
        ]
    )
    if deleted.returncode != 0:
        listed = run_az(
            [
                "sql", "server", "firewall-rule", "show",
                "--resource-group", GROUP,
                "--server", SERVER,
                "--name", RULE_NAME,
                "-o", "json",
            ]
        )
        if listed.returncode == 0:
            fail_with_az("temporary firewall rule delete failed", deleted)
    print("temporary firewall rule removed")


def connect():
    from mssql_python import connect as sql_connect

    return sql_connect(
        "Server=%s.database.windows.net;Database=%s;"
        "Authentication=ActiveDirectoryDefault;Encrypt=yes;"
        "TrustServerCertificate=no" % (SERVER, DATABASE)
    )


def runtime_client_id():
    client_id = os.environ.get("INVENTORY_RUNTIME_CLIENT_ID", "").strip()
    if not client_id:
        sys.exit("INVENTORY_RUNTIME_CLIENT_ID is missing")
    return client_id


def ensure_user(cursor, client_id):
    cursor.execute(
        "SELECT 1 FROM sys.database_principals WHERE name = ?",
        (RUNTIME_USER,),
    )
    if cursor.fetchone() is None:
        cursor.execute(
            "DECLARE @principal_name SYSNAME = ?; "
            "DECLARE @clientId UNIQUEIDENTIFIER = ?; "
            "DECLARE @castClientId NVARCHAR(MAX) = "
            "CONVERT(VARCHAR(MAX), CONVERT(VARBINARY(16), @clientId), 1); "
            "DECLARE @cmd NVARCHAR(MAX) = N'CREATE USER [' + @principal_name + "
            "N'] WITH SID = ' + @castClientId + N', TYPE = E;'; "
            "EXEC (@cmd);",
            (RUNTIME_USER, client_id),
        )
    for table in ("products", "sales", "shipments"):
        cursor.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.%s TO [uami-inventory]"
            % table
        )


def apply_schema():
    if not SCHEMA.is_file():
        sys.exit("inventory schema file is missing")
    client_id = runtime_client_id()
    conn = connect()
    try:
        cursor = conn.cursor()
        cursor.execute(SCHEMA.read_text())
        ensure_user(cursor, client_id)
        conn.commit()
    finally:
        conn.close()
    print("inventory schema and user are in place")


def main(argv):
    if len(argv) != 2 or argv[1] not in (
        "firewall-add",
        "sql",
        "firewall-remove",
    ):
        sys.exit("Usage: scripts/setup-inventory-db.py firewall-add|sql|firewall-remove")
    mode = argv[1]
    if mode == "firewall-add":
        add_temp_rule()
    elif mode == "sql":
        apply_schema()
    else:
        remove_temp_rule()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
