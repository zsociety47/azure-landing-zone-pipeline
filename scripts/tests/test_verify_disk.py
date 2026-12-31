#!/usr/bin/env python3
"""Unit tests for disk verify helpers. No Azure calls."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify = load("verify-disk")

# Live policy shape from az dataprotection backup-policy show.
LIVE_HOURLY_POLICY = {
    "name": "policy-disk-hourly",
    "properties": {
        "policyRules": [
            {
                "trigger": {
                    "objectType": "ScheduleBasedTriggerContext",
                    "schedule": {
                        "repeatingTimeIntervals": [
                            "R/2026-12-31T00:00:00+00:00/PT1H"
                        ],
                        "timeZone": "UTC",
                    },
                }
            },
            {"trigger": {}},
        ]
    },
}


class VerifyDiskTest(unittest.TestCase):
    def test_live_hourly_shape_passes(self):
        hourly, intervals = verify.policy_repeats_hourly(LIVE_HOURLY_POLICY)
        self.assertTrue(hourly)
        self.assertEqual(intervals, ["R/2026-12-31T00:00:00+00:00/PT1H"])

    def test_old_field_alone_does_not_pass(self):
        policy = {
            "name": "policy-disk-hourly",
            "properties": {
                "policyRules": [
                    {
                        "trigger": {
                            "scheduleRepeatingTimeIntervals": [
                                "R/2026-12-31T00:00:00+00:00/PT1H"
                            ]
                        }
                    }
                ]
            },
        }
        hourly, intervals = verify.policy_repeats_hourly(policy)
        self.assertFalse(hourly)
        self.assertEqual(intervals, [])

    def test_empty_policy_does_not_pass(self):
        hourly, intervals = verify.policy_repeats_hourly({})
        self.assertFalse(hourly)
        self.assertEqual(intervals, [])

    def test_missing_schedule_does_not_pass(self):
        policy = {
            "name": "policy-disk-hourly",
            "properties": {"policyRules": [{"trigger": {"objectType": "ScheduleBasedTriggerContext"}}]},
        }
        hourly, intervals = verify.policy_repeats_hourly(policy)
        self.assertFalse(hourly)
        self.assertEqual(intervals, [])


if __name__ == "__main__":
    unittest.main()
