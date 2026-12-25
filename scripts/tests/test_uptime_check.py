#!/usr/bin/env python3
"""Unit tests for the uptime check logic. No Azure calls."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "infra/labs/uptime/src"))
import check  # noqa: E402


WORDS = "Clinic status: open"
TARGET = {
    "name": "test-page",
    "address": "https://example.invalid/",
    "expected_words": WORDS,
}


class UptimeCheckTest(unittest.TestCase):
    def test_200_with_words_is_up(self):
        ok, reason = check.evaluate_response(200, f"<h1>{WORDS}</h1>", WORDS)
        self.assertTrue(ok)
        self.assertEqual(reason, "ok")

    def test_200_without_words_is_down(self):
        ok, reason = check.evaluate_response(200, "<h1>Clinic status: closed</h1>", WORDS)
        self.assertFalse(ok)
        self.assertEqual(reason, "content")

    def test_500_is_down(self):
        ok, reason = check.evaluate_response(500, WORDS, WORDS)
        self.assertFalse(ok)
        self.assertEqual(reason, "status")

    def test_timeout_is_down(self):
        def boom(address):
            raise TimeoutError("timeout")

        result = check.check_target(TARGET, fetcher=boom)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "timeout")
        self.assertEqual(result["status"], 0)

    def test_two_targets_are_checked_separately(self):
        targets = [
            TARGET,
            {
                "name": "second",
                "address": "https://example.invalid/second",
                "expected_words": WORDS,
            },
        ]

        def fake(address):
            if address.endswith("/second"):
                return 200, "missing"
            return 200, WORDS

        results = check.check_targets(targets, fetcher=fake)
        self.assertEqual(len(results), 2)
        self.assertTrue(results[0]["ok"])
        self.assertFalse(results[1]["ok"])
        self.assertEqual(results[1]["target"], "second")
        self.assertEqual(results[1]["reason"], "content")

    def test_empty_targets_setting_is_an_error(self):
        with self.assertRaises(ValueError):
            check.load_targets("")


if __name__ == "__main__":
    unittest.main()
