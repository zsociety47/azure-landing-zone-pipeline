#!/usr/bin/env python3
"""Unit tests for scripts/teardown-targets.py. No Azure calls."""
import datetime
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "teardown_targets", ROOT / "scripts/teardown-targets.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def write_labs(payload):
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    handle.write(json.dumps(payload))
    handle.close()
    return handle.name


def run_main(args):
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        code = mod.main(["teardown-targets.py", *args])
    finally:
        sys.stdout = old
    return code, buf.getvalue()


class TeardownTargetsTest(unittest.TestCase):
    def test_manual_hit(self):
        path = write_labs({"labs": {"cost": {"expires_on": "2026-12-31"}}})
        code, out = run_main(["manual", "--lab", "cost", "--file", path])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), ["cost"])

    def test_manual_miss(self):
        path = write_labs({"labs": {"cost": {"expires_on": "2026-12-31"}}})
        code, _out = run_main(["manual", "--lab", "other", "--file", path])
        self.assertEqual(code, 1)

    def test_expired(self):
        today = datetime.date(2026, 12, 20)
        targets, skipped = mod.pick("scheduled", {"cost": {"expires_on": "2026-12-19"}}, today=today)
        self.assertEqual(targets, ["cost"])
        self.assertEqual(skipped, [])

    def test_not_yet_expired(self):
        today = datetime.date(2026, 12, 20)
        targets, skipped = mod.pick("scheduled", {"cost": {"expires_on": "2026-12-21"}}, today=today)
        self.assertEqual(targets, [])
        self.assertEqual(skipped, [])

    def test_today(self):
        today = datetime.date(2026, 12, 20)
        targets, skipped = mod.pick("scheduled", {"cost": {"expires_on": "2026-12-20"}}, today=today)
        self.assertEqual(targets, [])
        self.assertEqual(skipped, [])

    def test_bad_date(self):
        today = datetime.date(2026, 12, 20)
        targets, skipped = mod.pick("scheduled", {"cost": {"expires_on": "20-12-2026"}}, today=today)
        self.assertEqual(targets, [])
        self.assertEqual(skipped, ["cost"])

    def test_missing_date(self):
        today = datetime.date(2026, 12, 20)
        targets, skipped = mod.pick("scheduled", {"cost": {}}, today=today)
        self.assertEqual(targets, [])
        self.assertEqual(skipped, ["cost"])

    def test_empty_file(self):
        path = write_labs({"labs": {}})
        code, out = run_main(["scheduled", "--file", path])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])


if __name__ == "__main__":
    unittest.main()
