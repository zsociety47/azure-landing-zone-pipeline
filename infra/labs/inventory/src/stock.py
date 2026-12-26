"""Sale, shipment, and restock rules. Parameterized SQL only."""
import html
import json
import logging
import os
import urllib.error
import urllib.request
import uuid

SALE_ID_MAX = 64


class SaleError(Exception):
    """A sale that must fail and retry, then dead-letter."""


def parse_sale(raw):
    """Return sale_id, product_id, quantity. Refuse a bad message."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    if not raw or not str(raw).strip():
        raise SaleError("sale message is empty")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as error:
        raise SaleError("sale message is not JSON") from error
    if not isinstance(payload, dict):
        raise SaleError("sale message is not an object")
    sale_id = str(payload.get("sale_id") or "").strip()
    if not sale_id or len(sale_id) > SALE_ID_MAX:
        raise SaleError("sale_id is missing or too long")
    try:
        product_id = int(payload.get("product_id"))
        quantity = int(payload.get("quantity"))
    except (TypeError, ValueError) as error:
        raise SaleError("product_id or quantity is not a number") from error
    if quantity <= 0:
        raise SaleError("quantity must be greater than zero")
    if product_id <= 0:
        raise SaleError("product_id must be greater than zero")
    return sale_id, product_id, quantity


def apply_sale(store, sale_id, product_id, quantity):
    """Lower stock and record the sale id in one transaction.

    A repeated sale id is a no-op. Stock cannot go below zero.
    """
    if quantity <= 0:
        raise SaleError("quantity must be greater than zero")
    return store.apply_sale(sale_id, product_id, quantity)


def apply_shipment(store, product_id, quantity):
    if quantity <= 0:
        raise SaleError("quantity must be greater than zero")
    return store.apply_shipment(product_id, quantity)


def restock_email(products, sales, advice):
    """Build the email. Invent nothing. Advice may be missing."""
    below = [item for item in products if item["stock"] < item["minimum"]]
    lines = ["<p>Restock list from the inventory tracker</p>"]
    if not sales:
        lines.append("<p>No sales in the last 30 days.</p>")
    else:
        lines.append("<p>Sales in the last 30 days: %d</p>" % len(sales))
        lines.append("<ul>")
        for sale in sales:
            lines.append(
                "<li>%s sold %s of product %s</li>"
                % (sale["created_at"], sale["quantity"], sale["product_id"])
            )
        lines.append("</ul>")
    if not below:
        lines.append("<p>No product is below its minimum.</p>")
    else:
        lines.append("<p>Products below minimum</p><ul>")
        for item in below:
            lines.append(
                "<li>%s: stock %s, minimum %s</li>"
                % (html.escape(str(item["name"])), item["stock"], item["minimum"])
            )
        lines.append("</ul>")
    if advice:
        lines.append("<p>Advice</p><p>%s</p>" % html.escape(str(advice)))
    else:
        lines.append("<p>Advice is unavailable. The list above is from the database.</p>")
    return {
        "subject": "Restock list from the inventory tracker",
        "body": "".join(lines),
    }


def post_logic_app(callback_url, payload):
    if not callback_url:
        raise SaleError("LOGIC_APP_CALLBACK_URL is empty")
    request = urllib.request.Request(
        callback_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status
    except urllib.error.URLError as error:
        logging.error("restock email call failed")
        raise SaleError("restock email call failed") from error


def new_sale_id():
    return str(uuid.uuid4())


def env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SaleError("%s is empty" % name)
    return value
