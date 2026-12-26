#!/usr/bin/env python3
"""Unit tests for inventory sale and restock rules. No Azure calls."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "infra/labs/inventory/src"))

from stock import SaleError, apply_sale, apply_shipment, parse_sale, restock_email


class FakeStore:
    def __init__(self):
        self.products = {1: {"name": "gauze", "stock": 5, "minimum": 2}}
        self.sales = {}
        self.shipments = []

    def apply_sale(self, sale_id, product_id, quantity):
        if sale_id in self.sales:
            return "duplicate"
        product = self.products.get(product_id)
        if product is None:
            raise SaleError("unknown product")
        if product["stock"] < quantity:
            raise SaleError("sale is larger than stock")
        product["stock"] -= quantity
        self.sales[sale_id] = quantity
        return "applied"

    def apply_shipment(self, product_id, quantity):
        product = self.products.get(product_id)
        if product is None:
            raise SaleError("unknown product")
        product["stock"] += quantity
        self.shipments.append(quantity)


class InventoryStockTest(unittest.TestCase):
    def test_same_sale_id_drops_stock_once(self):
        store = FakeStore()
        self.assertEqual(apply_sale(store, "sale-1", 1, 2), "applied")
        self.assertEqual(apply_sale(store, "sale-1", 1, 2), "duplicate")
        self.assertEqual(store.products[1]["stock"], 3)

    def test_sale_larger_than_stock_leaves_stock(self):
        store = FakeStore()
        with self.assertRaises(SaleError):
            apply_sale(store, "sale-2", 1, 9)
        self.assertEqual(store.products[1]["stock"], 5)
        self.assertEqual(store.sales, {})

    def test_unknown_product_leaves_stock(self):
        store = FakeStore()
        with self.assertRaises(SaleError):
            apply_sale(store, "sale-3", 99, 1)
        self.assertEqual(store.products[1]["stock"], 5)

    def test_bad_message_is_refused(self):
        with self.assertRaises(SaleError):
            parse_sale("not-json")
        with self.assertRaises(SaleError):
            parse_sale('{"sale_id":"a","product_id":1,"quantity":0}')
        with self.assertRaises(SaleError):
            parse_sale('{"sale_id":"a","product_id":1,"quantity":-1}')

    def test_zero_or_negative_quantity_is_refused(self):
        store = FakeStore()
        with self.assertRaises(SaleError):
            apply_sale(store, "sale-4", 1, 0)
        with self.assertRaises(SaleError):
            apply_shipment(store, 1, -2)
        self.assertEqual(store.products[1]["stock"], 5)

    def test_shipment_raises_stock(self):
        store = FakeStore()
        apply_shipment(store, 1, 4)
        self.assertEqual(store.products[1]["stock"], 9)

    def test_no_sales_email_says_so_and_invents_nothing(self):
        payload = restock_email(
            [{"name": "gauze", "stock": 1, "minimum": 2}],
            [],
            None,
        )
        self.assertIn("No sales in the last 30 days.", payload["body"])
        self.assertIn("gauze: stock 1, minimum 2", payload["body"])
        self.assertIn("Advice is unavailable", payload["body"])
        self.assertNotIn("you should order", payload["body"].lower())

    def test_failed_model_still_lists_products_below_minimum(self):
        payload = restock_email(
            [{"name": "tape", "stock": 1, "minimum": 8}],
            [{"created_at": "2026-12-01", "quantity": 1, "product_id": 1}],
            None,
        )
        self.assertIn("tape: stock 1, minimum 8", payload["body"])
        self.assertIn("Advice is unavailable", payload["body"])

    def test_email_escapes_product_names_and_advice(self):
        payload = restock_email(
            [{"name": "<gauze>", "stock": 1, "minimum": 2}],
            [],
            "<b>order</b>",
        )
        self.assertIn("&lt;gauze&gt;: stock 1, minimum 2", payload["body"])
        self.assertIn("&lt;b&gt;order&lt;/b&gt;", payload["body"])
        self.assertNotIn("<gauze>", payload["body"])
        self.assertNotIn("<b>order</b>", payload["body"])


if __name__ == "__main__":
    unittest.main()
