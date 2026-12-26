"""Azure SQL access with the managed identity. Parameterized queries only."""
import os

from mssql_python import connect

from stock import SaleError


def connection_string():
    server = os.environ.get("SQL_SERVER", "").strip()
    database = os.environ.get("SQL_DATABASE", "").strip()
    client_id = os.environ.get("SQL_IDENTITY_CLIENT_ID", "").strip()
    if not server or not database or not client_id:
        raise SaleError("SQL settings are empty")
    return (
        "Server=%s;Database=%s;Authentication=ActiveDirectoryMSI;"
        "UID=%s;Encrypt=yes;TrustServerCertificate=no"
        % (server, database, client_id)
    )


def connect_sql():
    return connect(connection_string())


class SqlStore:
    def apply_sale(self, sale_id, product_id, quantity):
        with connect_sql() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "INSERT INTO sales (sale_id, product_id, quantity) "
                    "VALUES (?, ?, ?)",
                    (sale_id, product_id, quantity),
                )
            except Exception as error:
                conn.rollback()
                cursor.execute(
                    "SELECT 1 FROM sales WHERE sale_id = ?",
                    (sale_id,),
                )
                if cursor.fetchone():
                    return "duplicate"
                raise SaleError("sale insert failed") from error
            cursor.execute(
                "SELECT stock FROM products WHERE product_id = ?",
                (product_id,),
            )
            row = cursor.fetchone()
            if row is None:
                conn.rollback()
                raise SaleError("unknown product")
            cursor.execute(
                "UPDATE products SET stock = stock - ? "
                "WHERE product_id = ? AND stock >= ?",
                (quantity, product_id, quantity),
            )
            if cursor.rowcount != 1:
                conn.rollback()
                raise SaleError("sale is larger than stock")
            conn.commit()
            return "applied"

    def apply_shipment(self, product_id, quantity):
        with connect_sql() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE products SET stock = stock + ? WHERE product_id = ?",
                (quantity, product_id),
            )
            if cursor.rowcount != 1:
                conn.rollback()
                raise SaleError("unknown product")
            cursor.execute(
                "INSERT INTO shipments (product_id, quantity) VALUES (?, ?)",
                (product_id, quantity),
            )
            conn.commit()

    def list_products(self):
        with connect_sql() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT product_id, name, stock, minimum FROM products "
                "ORDER BY name"
            )
            rows = cursor.fetchall()
        return [
            {
                "product_id": row[0],
                "name": row[1],
                "stock": row[2],
                "minimum": row[3],
            }
            for row in rows
        ]

    def sales_last_30_days(self):
        with connect_sql() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT sale_id, product_id, quantity, created_at "
                "FROM sales WHERE created_at >= DATEADD(day, -30, SYSUTCDATETIME()) "
                "ORDER BY created_at"
            )
            rows = cursor.fetchall()
        return [
            {
                "sale_id": row[0],
                "product_id": row[1],
                "quantity": row[2],
                "created_at": str(row[3]),
            }
            for row in rows
        ]
