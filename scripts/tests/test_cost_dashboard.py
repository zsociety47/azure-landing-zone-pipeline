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
        self.assertNotIn("abs(", LOCALS)
        self.assertIn(
            "if(less(float(item()?['Last7']), 0), sub(0, float(item()?['Last7'])), float(item()?['Last7']))",
            LOCALS,
        )
        self.assertIn(
            "if(less(float(item()?['Change']), 0), sub(0, float(item()?['Change'])), float(item()?['Change']))",
            LOCALS,
        )

    def test_join_services_reads_compose_outputs(self):
        self.assertIn('foreach = "@outputs(\'Compose_services\')"', LOGIC)
        self.assertNotIn("body('Compose_services')", LOGIC)
        self.assertNotIn("body('Compose_last7_cost')", LOGIC)
        self.assertNotIn("body('Compose_prev7_cost')", LOGIC)

    def test_prev7_query_runs_after_last7(self):
        prev = LOGIC.split('name         = "Query_prev7"')[1].split(
            'name         = "Select_last7"'
        )[0]
        self.assertIn("Query_last7 = [\"Succeeded\"]", prev)
        self.assertEqual(LOGIC.count('type            = "exponential"'), 2)
        self.assertEqual(LOGIC.count('minimumInterval = "PT30S"'), 2)
        self.assertEqual(LOGIC.count('maximumInterval = "PT5M"'), 2)

    def test_workbook_transformer_uses_columnid(self):
        self.assertIn('columnid = "value"', WORKBOOK)
        self.assertIn('columnid = "label"', WORKBOOK)
        self.assertIn('columnid = "selected"', WORKBOOK)
        self.assertNotIn('{ id = "value"', WORKBOOK)
        self.assertNotIn('columnid = "Cost"', WORKBOOK)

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

    def test_workbook_has_one_cost_management_query(self):
        self.assertEqual(WORKBOOK.count("queryType = 12"), 1)
        self.assertEqual(WORKBOOK.count("Microsoft.CostManagement/query"), 1)
        self.assertIn('name = "ServiceName"', WORKBOOK)
        self.assertIn('name = "ResourceGroupName"', WORKBOOK)
        self.assertIn('granularity = "Daily"', WORKBOOK)
        self.assertNotIn("last7_cost_body", WORKBOOK)
        self.assertIn("spend_by_service_query", WORKBOOK)
        self.assertIn("spend_by_rg_query", WORKBOOK)
        self.assertIn("spend_by_week_query", WORKBOOK)
        self.assertIn("{SpendRange:startISO}", WORKBOOK)
        self.assertIn("No cost data to show. The cost query may have failed; wait a minute and refresh.", WORKBOOK)
        self.assertEqual(WORKBOOK.count("noDataMessage = local.spend_no_data_message"), 3)
        self.assertNotIn("union", WORKBOOK)
        self.assertNotIn("print Message", WORKBOOK)
        self.assertIn("| order by Cost desc", WORKBOOK)
        self.assertIn("| order by WeekStart asc", WORKBOOK)
        self.assertIn("row[2]", WORKBOOK)
        self.assertIn("row[3]", WORKBOOK)
        self.assertIn("row[4]", WORKBOOK)

    def test_service_and_rg_use_full_days_ending_yesterday(self):
        new_filter = "Day >= startofday(todatetime('{SpendRange:startISO}')) and Day < startofday(todatetime('{SpendRange:endISO}'))"
        self.assertEqual(WORKBOOK.count(new_filter), 2)
        self.assertNotIn("Day <= endofday(todatetime('{SpendRange:endISO}'))", WORKBOOK)
        self.assertIn("## Spend by service\\n\\nFull days, ending yesterday (UTC).", WORKBOOK)
        self.assertIn("## Spend by resource group\\n\\nFull days, ending yesterday (UTC).", WORKBOOK)
        self.assertIn('json = "## Spend by week"', WORKBOOK)
        week_query = WORKBOOK.split("spend_by_week_query")[1].split("QUERY")[1]
        self.assertNotIn("{SpendRange:startISO}", week_query)

    def test_change_count_tile_uses_label_and_count(self):
        self.assertIn('visualization = "tiles"', WORKBOOK)
        self.assertIn("tileSettings", WORKBOOK)
        self.assertIn('columnMatch = "Label"', WORKBOOK)
        self.assertIn('columnMatch = "Count"', WORKBOOK)
        self.assertIn("formatter   = 12", WORKBOOK)
        self.assertIn("| count", LOCALS)
        self.assertIn('| extend Label = "Changes this month"', LOCALS)
        title = WORKBOOK.split("titleContent")[1].split("leftContent")[0]
        left = WORKBOOK.split("leftContent")[1].split("showBorder")[0]
        self.assertIn('columnMatch = "Label"', title)
        self.assertNotIn('columnMatch = "Count"', title)
        self.assertIn('columnMatch = "Count"', left)
        self.assertIn("formatter   = 12", left)


if __name__ == "__main__":
    unittest.main()
