"""See stock, add a product, record a sale, log a shipment, set a minimum."""
import json
import logging
import os
import urllib.parse
import uuid

from flask import Flask, redirect, render_template_string, request, url_for

LOGGER_NAME = "inventory"
logger = logging.getLogger(LOGGER_NAME)


class SaleError(Exception):
    """A shipment or minimum change that must fail without changing stock."""


app = Flask(__name__)

PAGE = """
<!doctype html>
<title>Inventory</title>
<h1>Inventory</h1>
<p><a href="/health">health</a></p>
<table border="1" cellpadding="4">
<tr><th>ID</th><th>Product</th><th>Stock</th><th>Minimum</th></tr>
{% for item in products %}
<tr><td>{{ item.product_id }}</td><td>{{ item.name }}</td><td>{{ item.stock }}</td><td>{{ item.minimum }}</td></tr>
{% endfor %}
</table>
<h2>Add a product</h2>
<form method="post" action="/products">
  <input name="name" required>
  <input name="stock" type="number" min="0" value="0">
  <input name="minimum" type="number" min="0" value="0">
  <button type="submit">Add</button>
</form>
<h2>Record a sale</h2>
<form method="post" action="/sales">
  <input name="product_id" type="number" min="1" required>
  <input name="quantity" type="number" min="1" required>
  <button type="submit">Send sale</button>
</form>
<h2>Log a shipment</h2>
<form method="post" action="/shipments">
  <input name="product_id" type="number" min="1" required>
  <input name="quantity" type="number" min="1" required>
  <button type="submit">Add stock</button>
</form>
<h2>Set a minimum</h2>
<form method="post" action="/minimum">
  <input name="product_id" type="number" min="1" required>
  <input name="minimum" type="number" min="0" required>
  <button type="submit">Save</button>
</form>
{% if error %}<p>{{ error }}</p>{% endif %}
"""


def enable_logs():
    logging.basicConfig(level=logging.INFO)
    logger.setLevel(logging.INFO)
    connection = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "").strip()
    if not connection:
        return
    try:
        from azure.identity import ManagedIdentityCredential
        from azure.monitor.opentelemetry import configure_azure_monitor

        client_id = os.environ.get("AZURE_CLIENT_ID", "").strip() or None
        configure_azure_monitor(
            connection_string=connection,
            credential=ManagedIdentityCredential(client_id=client_id),
            logger_name=LOGGER_NAME,
        )
    except Exception as error:
        logger.error("application logging setup failed: %s", type(error).__name__)


enable_logs()


def log_failure(action, error):
    logger.error("%s failed: %s", action, type(error).__name__)


def other_origin():
    host = request.host
    origin = (request.headers.get("Origin") or "").strip()
    referer = (request.headers.get("Referer") or "").strip()
    source = origin or referer
    if not source:
        return False
    return urllib.parse.urlparse(source).netloc != host


@app.before_request
def refuse_other_origin():
    if request.method == "POST" and other_origin():
        logger.error("form post from another origin refused")
        return ("forbidden", 403)
    return None


def sql():
    from mssql_python import connect

    server = os.environ["SQL_SERVER"]
    database = os.environ["SQL_DATABASE"]
    client_id = os.environ["SQL_IDENTITY_CLIENT_ID"]
    return connect(
        "Server=%s;Database=%s;Authentication=ActiveDirectoryMSI;"
        "UID=%s;Encrypt=yes;TrustServerCertificate=no"
        % (server, database, client_id)
    )


def list_products():
    with sql() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT product_id, name, stock, minimum FROM products ORDER BY name"
        )
        rows = cursor.fetchall()
    return [
        {"product_id": row[0], "name": row[1], "stock": row[2], "minimum": row[3]}
        for row in rows
    ]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    error = request.args.get("error")
    try:
        products = list_products()
    except Exception as error_read:
        log_failure("stock read", error_read)
        products = []
        error = error or "stock is unreadable"
    return render_template_string(PAGE, products=products, error=error)


@app.post("/products")
def add_product():
    name = (request.form.get("name") or "").strip()
    try:
        stock = int(request.form.get("stock") or 0)
        minimum = int(request.form.get("minimum") or 0)
    except ValueError:
        return redirect(url_for("home", error="stock and minimum must be numbers"))
    if not name or stock < 0 or minimum < 0:
        return redirect(url_for("home", error="product values are not valid"))
    try:
        with sql() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO products (name, stock, minimum) VALUES (?, ?, ?)",
                (name, stock, minimum),
            )
            conn.commit()
    except Exception as error:
        log_failure("product insert", error)
        return redirect(url_for("home", error="product was not saved"))
    return redirect(url_for("home"))


@app.post("/sales")
def record_sale():
    try:
        product_id = int(request.form.get("product_id"))
        quantity = int(request.form.get("quantity"))
    except (TypeError, ValueError):
        return redirect(url_for("home", error="sale values are not valid"))
    if product_id <= 0 or quantity <= 0:
        return redirect(url_for("home", error="quantity must be greater than zero"))
    sale_id = str(uuid.uuid4())
    try:
        from azure.identity import ManagedIdentityCredential
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        namespace = os.environ["SERVICEBUS_NAMESPACE"]
        queue = os.environ["SALES_QUEUE"]
        client_id = os.environ["SQL_IDENTITY_CLIENT_ID"]
        credential = ManagedIdentityCredential(client_id=client_id)
        body = json.dumps(
            {"sale_id": sale_id, "product_id": product_id, "quantity": quantity}
        )
        with ServiceBusClient(namespace, credential) as client:
            sender = client.get_queue_sender(queue)
            with sender:
                sender.send_messages(ServiceBusMessage(body, message_id=sale_id))
    except Exception as error:
        log_failure("sale send", error)
        return redirect(url_for("home", error="sale was not sent"))
    return redirect(url_for("home"))


@app.post("/shipments")
def log_shipment():
    try:
        product_id = int(request.form.get("product_id"))
        quantity = int(request.form.get("quantity"))
    except (TypeError, ValueError):
        return redirect(url_for("home", error="shipment values are not valid"))
    if product_id <= 0 or quantity <= 0:
        return redirect(url_for("home", error="quantity must be greater than zero"))
    try:
        with sql() as conn:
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
    except SaleError as error:
        return redirect(url_for("home", error=str(error)))
    except Exception as error:
        log_failure("shipment write", error)
        return redirect(url_for("home", error="shipment was not saved"))
    return redirect(url_for("home"))


@app.post("/minimum")
def set_minimum():
    try:
        product_id = int(request.form.get("product_id"))
        minimum = int(request.form.get("minimum"))
    except (TypeError, ValueError):
        return redirect(url_for("home", error="minimum values are not valid"))
    if product_id <= 0 or minimum < 0:
        return redirect(url_for("home", error="minimum is not valid"))
    try:
        with sql() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE products SET minimum = ? WHERE product_id = ?",
                (minimum, product_id),
            )
            conn.commit()
    except Exception as error:
        log_failure("minimum write", error)
        return redirect(url_for("home", error="minimum was not saved"))
    return redirect(url_for("home"))
