#!/usr/bin/env python3
"""Unit tests for the network verify and proof scripts. No Azure calls."""
import datetime
import importlib.util
import io
import pathlib
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify = load("verify-network")
proofs = load("verify-network-proofs")

RECORDS_IP, REPORTING_IP, STORE_IP = "10.80.1.4", "10.80.2.4", "10.80.1.68"
GOOD_PEER = "PEER=CLOSED"
GOOD_SITES = "MS=200\nMSEXIT=0\nEX=000\nEXEXIT=35"
GOOD_STORE = f"STOREIP={STORE_IP}\nSTORE=OPEN"


def stamp(offset_seconds):
    moment = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=offset_seconds)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f") + "7Z"


class FakeAzure:
    def __init__(self):
        self.firewall = True
        self.listed = True
        self.peer, self.sites, self.store = GOOD_PEER, GOOD_SITES, GOOD_STORE
        self.access = "Disabled"
        self.status = 403
        self.rows = [{"TimeGenerated": stamp(60), "TableName": "PrimaryResult"}]
        self.empty_polls = 0
        self.queries, self.commands = [], []
        self.clock = 0.0

    def az(self, *args):
        if args[:2] == ("account", "show"):
            return {"id": "example"}
        if args[:2] == ("resource", "list"):
            if not self.listed:
                return None
            return [{"name": "afw-hub", "type": "Microsoft.Network/azureFirewalls"}] if self.firewall else []
        if args[:3] == ("network", "firewall", "show"):
            return {"name": "afw-hub"} if self.firewall else None
        if args[:3] == ("network", "nic", "show"):
            address = RECORDS_IP if "nic-records" in args else REPORTING_IP
            return {"ipConfigurations": [{"privateIPAddress": address}]}
        if args[:3] == ("storage", "account", "show"):
            return {"publicNetworkAccess": self.access}
        if args[:3] == ("vm", "run-command", "invoke"):
            script = args[-1]
            self.commands.append(script)
            out = self.peer if REPORTING_IP in script else self.sites if "example.com" in script else self.store
            if out is None:
                return None
            return {"value": [{"message": f"Enable succeeded: \n[stdout]\n{out}\n\n[stderr]\n"}]}
        if args[:4] == ("monitor", "log-analytics", "workspace", "show"):
            return {"customerId": "example-workspace"}
        if args[:3] == ("monitor", "log-analytics", "query"):
            self.queries.append(args[args.index("--analytics-query") + 1])
            return [] if len(self.queries) <= self.empty_polls else self.rows
        return None

    def urlopen(self, url, timeout=None):
        if self.status is None:
            raise urllib.error.URLError("offline")
        raise urllib.error.HTTPError(url, self.status, "refused", {}, None)

    def sleep(self, seconds):
        self.clock += seconds

    def run(self):
        buf = io.StringIO()
        with mock.patch.object(proofs, "az", side_effect=self.az), \
                mock.patch.object(urllib.request, "urlopen", side_effect=self.urlopen), \
                mock.patch.object(time, "sleep", side_effect=self.sleep), \
                mock.patch.object(time, "monotonic", side_effect=lambda: self.clock), \
                mock.patch("sys.stdout", buf):
            code = proofs.main()
        return code, buf.getvalue().splitlines()


class ProofsTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeAzure()

    def assert_fails(self, number, reason):
        code, lines = self.fake.run()
        self.assertEqual(code, 1)
        self.assertEqual(len(lines), 3)
        for index, line in enumerate(lines, 1):
            if index == number:
                self.assertIn(f"FAIL (found {reason}", line)
            else:
                self.assertTrue(line.endswith(": PASS"), line)

    def test_all_proofs_pass_without_printing_addresses(self):
        code, lines = self.fake.run()
        self.assertEqual(code, 0, lines)
        self.assertTrue(all(line.endswith(": PASS") for line in lines))
        self.assertNotIn("10.80.", "\n".join(lines))

    def test_firewall_off_skips_without_run_command(self):
        self.fake.firewall = False
        code, lines = self.fake.run()
        self.assertEqual(code, 0)
        self.assertTrue(all(line.endswith("SKIP (firewall is off)") for line in lines))
        self.assertEqual(self.fake.commands, [])

    def test_unreadable_resource_list_fails(self):
        self.fake.listed = False
        code, lines = self.fake.run()
        self.assertEqual(code, 1)
        self.assertTrue(all("FAIL" in line for line in lines))

    def test_proof_1_open_connection_fails(self):
        self.fake.peer = "PEER=OPEN"
        self.assert_fails(1, "connection open")

    def test_empty_or_failed_run_command_fails(self):
        for number, field in ((1, "peer"), (2, "sites"), (3, "store")):
            for out in ("", None):
                self.fake = FakeAzure()
                setattr(self.fake, field, out)
                self.assert_fails(number, "no usable Run Command result")

    def test_proof_2_ignores_unlabelled_output(self):
        self.fake.sites = "200\n000"
        self.assert_fails(2, "no usable Run Command result")

    def test_proof_2_wrong_results_fail(self):
        for out, reason in (
            ("MS=000\nMSEXIT=28\nEX=200\nEXEXIT=0", "www.microsoft.com status 0"),
            ("MS=200\nMSEXIT=0\nEX=200\nEXEXIT=0", "example.com status 200"),
            ("MS=200\nMSEXIT=0\nEX=000\nEXEXIT=6", "example.com status 0, curl exit 6"),
            ("MS=200\nMSEXIT=0\nEX=000\nEXEXIT=127", "example.com status 0, curl exit 127"),
        ):
            self.fake.sites = out
            self.assert_fails(2, reason)

    def test_proof_3_public_access_on_fails(self):
        self.fake.access = "Enabled"
        self.assert_fails(3, "public network access Enabled")

    def test_proof_3_other_public_status_fails(self):
        self.fake.status = 409
        self.assert_fails(3, "public request status 409")
        self.fake.status = None
        self.assert_fails(3, "public request status unreachable")

    def test_proof_3_private_half_failures(self):
        for out, reason in (
            ("STOREIP=10.80.1.128\nSTORE=OPEN", "store name resolved outside"),
            (f"STOREIP={STORE_IP},10.80.1.4\nSTORE=OPEN", "store name resolved outside"),
            ("STOREIP=", "store name did not resolve"),
            (f"STOREIP={STORE_IP}\nSTORE=CLOSED", "no TCP 443 connection"),
        ):
            self.fake.store = out
            self.assert_fails(3, reason)

    def test_late_rows_pass(self):
        self.fake.empty_polls = 6
        code, lines = self.fake.run()
        self.assertEqual(code, 0, lines)
        self.assertGreater(self.fake.clock, 0)
        self.assertLess(self.fake.clock, 600)

    def test_missing_old_or_failed_rows_fail_after_ten_minutes(self):
        for rows, reason in (
            ([], "no new deny row"),
            ([{"TimeGenerated": stamp(-60)}], "no new deny row"),
            ([{"TimeGenerated": "garbage"}], "no new deny row"),
            (None, "log query failed"),
        ):
            self.fake = FakeAzure()
            self.fake.rows = rows
            code, lines = self.fake.run()
            self.assertEqual(code, 1)
            self.assertIn(reason, lines[0])
            self.assertIn(reason, lines[1])
            self.assertTrue(lines[2].endswith(": PASS"))
            self.assertEqual(self.fake.clock, 600)

    def test_queries_start_at_this_run(self):
        started = datetime.datetime(2026, 12, 29, 3, 0, 0, tzinfo=datetime.timezone.utc)
        for query in proofs.log_queries(started, RECORDS_IP, REPORTING_IP).values():
            self.assertIn("TimeGenerated > datetime(2026-12-29T03:00:00.000000Z)", query)
            self.assertNotIn("ago(", query)


def rule(direction, access, source, destination, priority=100, port="443", protocol="Tcp"):
    return {"name": "r", "direction": direction, "access": access, "protocol": protocol,
            "sourceAddressPrefix": source, "destinationAddressPrefix": destination,
            "destinationPortRange": port, "priority": priority}


def deny(source, priority=100):
    return rule("Inbound", "Deny", source, "*", priority, "*", "*")


class VerifyNetworkTest(unittest.TestCase):
    def setUp(self):
        self.rules = {
            "nsg-records": [deny("10.80.2.0/24")],
            "nsg-reporting": [deny("10.80.1.0/24")],
            "nsg-records-store": [rule("Inbound", "Allow", "10.80.1.0/26", "10.80.1.64/26"),
                                  deny("VirtualNetwork", 4000)],
        }

    def results(self):
        def fake_az(*args):
            if args[:2] == ("account", "show"):
                return {"id": "example"}
            if args[:3] == ("network", "nsg", "show"):
                return {"securityRules": self.rules[args[-1]]}
            return None

        buf = io.StringIO()
        with mock.patch.object(verify, "az", side_effect=fake_az), mock.patch("sys.stdout", buf):
            verify.main()
        return {line[:2]: line for line in buf.getvalue().splitlines()}

    def assert_result(self, number, passed):
        lines = self.results()
        self.assertIn(number, lines)
        self.assertEqual(lines[number].endswith(": PASS"), passed, lines[number])

    def test_deny_rules_pass(self):
        for number in ("24", "25", "26"):
            self.assert_result(number, True)

    def test_missing_or_partial_machine_deny_fails(self):
        self.rules["nsg-records"] = []
        self.rules["nsg-reporting"] = [rule("Inbound", "Deny", "10.80.1.0/24", "*")]
        self.assert_result("24", False)
        self.assert_result("25", False)

    def test_store_deny_missing_or_first_fails(self):
        allow = self.rules["nsg-records-store"][0]
        for rules in ([allow], [allow, deny("VirtualNetwork", 100)]):
            self.rules["nsg-records-store"] = rules
            self.assert_result("26", False)


if __name__ == "__main__":
    unittest.main()
