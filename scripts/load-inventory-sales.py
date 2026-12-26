#!/usr/bin/env python3
"""Load 30 days of made-up sales. Run only after Zeon says yes.

Needs: az signed in, inventory database reachable, schema already applied.
Prints counts only. Does not print ids or emails.
"""
import datetime
import os
import sys
import uuid

PRODUCTS = (
    ("gauze", 40, 10),
    ("tape", 25, 8),
    ("gloves", 60, 15),
)


def connect():
    from mssql_python import connect as sql_connect

    server = os.environ.get("SQL_SERVER", "sql-inventory-zeon01.database.windows.net")
    database = os.environ.get("SQL_DATABASE", "sqldb-inventory")
    return sql_connect(
        "Server=%s;Database=%s;Authentication=ActiveDirectoryDefault;"
        "Encrypt=yes;TrustServerCertificate=no" % (server, database)
    )


def main():
    conn = connect()
    cursor = conn.cursor()
    product_ids = []
    for name, stock, minimum in PRODUCTS:
        cursor.execute("SELECT product_id FROM products WHERE name = ?", (name,))
        row = cursor.fetchone()
        if row:
            product_ids.append(row[0])
            continue
        cursor.execute(
            "INSERT INTO products (name, stock, minimum) VALUES (?, ?, ?)",
            (name, stock, minimum),
        )
        cursor.execute("SELECT product_id FROM products WHERE name = ?", (name,))
        product_ids.append(cursor.fetchone()[0])
    today = datetime.datetime.now(datetime.timezone.utc).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    inserted = 0
    for day in range(30):
        when = today - datetime.timedelta(days=day)
        product_id = product_ids[day % len(product_ids)]
        sale_id = "made-up-%s" % uuid.uuid4()
        cursor.execute(
            "INSERT INTO sales (sale_id, product_id, quantity, created_at) "
            "VALUES (?, ?, ?, ?)",
            (sale_id, product_id, 1, when),
        )
        cursor.execute(
            "UPDATE products SET stock = CASE WHEN stock > 0 THEN stock - 1 ELSE 0 END "
            "WHERE product_id = ?",
            (product_id,),
        )
        inserted += 1
    conn.commit()
    conn.close()
    print("made-up sales inserted: %d" % inserted)
    return 0


if __name__ == "__main__":
    sys.exit(main())
