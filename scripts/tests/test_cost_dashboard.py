#!/usr/bin/env python3
"""Text checks for the cost dashboard Terraform. No Azure calls."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOGIC = (ROOT / "infra/labs/cost/logic-daily.tf").read_text()
LOCALS = (ROOT / "infra/labs/cost/locals.tf").read_text()
WORKBOOK = (ROOT / "infra/labs/cost/workbook.tf").read_text()


class CostDashboardTest(unittest.TestCase):
    def test_totals_use_increment_variable(self):
        self.assertIn('type = "IncrementVariable"', LOGIC)
        self.assertNotIn('type = "SetVariable"', LOGIC)
        self.assertIn('value = "@float(outputs(\'Compose_last7_cost\'))"', LOGIC)
        self.assertIn('value = "@float(outputs(\'Compose_prev7_cost\'))"', LOGIC)

    def test_zero_prints_as_zero_dollars(self):
        self.assertIn("equals(float(item()?['Last7']), 0)", LOCALS)
        self.assertIn("'$0.00'", LOCALS)
        self.assertIn("abs(float(item()?['Last7']))", LOCALS)
        self.assertIn("abs(float(item()?['Change']))", LOCALS)

    def test_workbook_transformer_uses_columnid(self):
        self.assertIn('columnid = "Cost"', WORKBOOK)
        self.assertIn('columnid = "ServiceName"', WORKBOOK)
        self.assertIn('columnid = "ResourceGroupName"', WORKBOOK)
        self.assertNotIn('{ id = "Cost"', WORKBOOK)

    def test_workbook_time_range_uses_iso(self):
        self.assertIn("{SpendRange:startISO}", WORKBOOK)
        self.assertIn("{SpendRange:endISO}", WORKBOOK)
        self.assertIn("{WeekRange:startISO}", WORKBOOK)
        self.assertIn("{WeekRange:endISO}", WORKBOOK)
        self.assertNotIn("{SpendRange:start}", WORKBOOK)
        self.assertNotIn("{WeekRange:start}", WORKBOOK)

    def test_weekly_panel_reads_hidden_daily_parameter(self):
        self.assertIn('name               = "DailyCost"', WORKBOOK)
        self.assertIn("isHiddenWhenLocked = true", WORKBOOK)
        self.assertIn("multiSelect        = true", WORKBOOK)
        self.assertIn("{DailyCost}", WORKBOOK)
        self.assertNotIn("exportParameterName", WORKBOOK)
        self.assertIn("range i from 0 to iff(n == 0, 0, n - 1) step 1", WORKBOOK)
        self.assertNotIn("range i = 0 to", WORKBOOK)


if __name__ == "__main__":
    unittest.main()
