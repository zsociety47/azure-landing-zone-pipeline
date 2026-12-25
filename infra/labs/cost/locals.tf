# expires-on comes from the lab list, so it is not typed twice.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.cost.expires_on
  }

  # The subscription id comes from the alert body at run time. It is not written here.
  subscription_from_alert = "split(coalesce(triggerBody()?['data']?['alertContext']?['AlertData']?['Scope'], triggerBody()?['data']?['essentials']?['alertTargetIDs']?[0]), '/')[2]"

  # logic-cost-daily has no alert body. The workflow id holds the subscription.
  subscription_from_workflow = "split(workflow()?['id'], '/')[2]"

  # Last 7 full days and the 7 before, ending yesterday (UTC dates).
  last7_from  = "concat(formatDateTime(addDays(utcNow(), -7), 'yyyy-MM-dd'), 'T00:00:00+00:00')"
  last7_to    = "concat(formatDateTime(addDays(utcNow(), -1), 'yyyy-MM-dd'), 'T23:59:59+00:00')"
  prev7_from  = "concat(formatDateTime(addDays(utcNow(), -14), 'yyyy-MM-dd'), 'T00:00:00+00:00')"
  prev7_to    = "concat(formatDateTime(addDays(utcNow(), -8), 'yyyy-MM-dd'), 'T23:59:59+00:00')"
  last7_label = "concat(formatDateTime(addDays(utcNow(), -7), 'MMM d'), ' to ', formatDateTime(addDays(utcNow(), -1), 'MMM d'))"
  prev7_label = "concat(formatDateTime(addDays(utcNow(), -14), 'MMM d'), ' to ', formatDateTime(addDays(utcNow(), -8), 'MMM d'))"

  # Exactly 0 prints $0.00. Amounts under one cent use the absolute value,
  # so a credit of one cent or more still prints its signed value.
  # Microsoft's math function table lists add, div, max, min, mod, mul, pow,
  # rand, range, and sub. It does not list abs, so the absolute value is
  # if(less(x, 0), sub(0, x), x).
  abs_last7           = "if(less(float(item()?['Last7']), 0), sub(0, float(item()?['Last7'])), float(item()?['Last7']))"
  abs_prev7           = "if(less(float(item()?['Previous7']), 0), sub(0, float(item()?['Previous7'])), float(item()?['Previous7']))"
  abs_change          = "if(less(float(item()?['Change']), 0), sub(0, float(item()?['Change'])), float(item()?['Change']))"
  format_money_last7  = "if(equals(float(item()?['Last7']), 0), if(equals(toUpper(string(item()?['Currency'])), 'USD'), '$0.00', concat('0.00 ', string(item()?['Currency']))), if(less(${local.abs_last7}, 0.01), concat(if(less(float(item()?['Last7']), 0), '-', ''), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(less(float(item()?['Last7']), 0), concat('-', if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(${local.abs_last7}, '0.00')), concat(formatNumber(${local.abs_last7}, '0.00'), ' ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(float(item()?['Last7']), '0.00')), concat(formatNumber(float(item()?['Last7']), '0.00'), ' ', string(item()?['Currency']))))))"
  format_money_prev7  = "if(equals(float(item()?['Previous7']), 0), if(equals(toUpper(string(item()?['Currency'])), 'USD'), '$0.00', concat('0.00 ', string(item()?['Currency']))), if(less(${local.abs_prev7}, 0.01), concat(if(less(float(item()?['Previous7']), 0), '-', ''), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(less(float(item()?['Previous7']), 0), concat('-', if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(${local.abs_prev7}, '0.00')), concat(formatNumber(${local.abs_prev7}, '0.00'), ' ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(float(item()?['Previous7']), '0.00')), concat(formatNumber(float(item()?['Previous7']), '0.00'), ' ', string(item()?['Currency']))))))"
  format_money_change = "if(equals(float(item()?['Change']), 0), if(equals(toUpper(string(item()?['Currency'])), 'USD'), '$0.00', concat('0.00 ', string(item()?['Currency']))), if(less(${local.abs_change}, 0.01), concat(if(less(float(item()?['Change']), 0), '-', ''), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(less(float(item()?['Change']), 0), concat('-', if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(${local.abs_change}, '0.00')), concat(formatNumber(${local.abs_change}, '0.00'), ' ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(float(item()?['Change']), '0.00')), concat(formatNumber(float(item()?['Change']), '0.00'), ' ', string(item()?['Currency']))))))"

  # Same Administrative write/delete filters as changes_query. The workbook
  # table shows the rows. Caller, claims, and full resource ids stay out.
  changes_table_query = <<-QUERY
    AzureActivity
    | where TimeGenerated >= startofmonth(now())
    | where CategoryValue == "Administrative"
    | where ActivityStatusValue in ("Success", "Succeeded")
    | where OperationNameValue endswith "/write" or OperationNameValue endswith "/delete"
    | extend ResourceIdParts = split(_ResourceId, "/")
    | extend Resource = iff(array_length(ResourceIdParts) <= 3 or isempty(tostring(ResourceIdParts[(-1)])), "(subscription)", tostring(ResourceIdParts[(-1)]))
    | summarize changedAt = max(TimeGenerated) by CorrelationId, OperationNameValue, Resource
    | top 20 by changedAt desc
    | project changedAt, operation = OperationNameValue, resource = Resource
  QUERY

  changes_count_query = <<-QUERY
    AzureActivity
    | where TimeGenerated >= startofmonth(now())
    | where CategoryValue == "Administrative"
    | where ActivityStatusValue in ("Success", "Succeeded")
    | where OperationNameValue endswith "/write" or OperationNameValue endswith "/delete"
    | extend ResourceIdParts = split(_ResourceId, "/")
    | extend Resource = iff(array_length(ResourceIdParts) <= 3 or isempty(tostring(ResourceIdParts[(-1)])), "(subscription)", tostring(ResourceIdParts[(-1)]))
    | summarize TimeGenerated = max(TimeGenerated) by CorrelationId, OperationNameValue, Resource
    | count
    | extend Label = "Changes this month"
  QUERY

  # AzureActivity columns from the Microsoft table reference:
  # TimeGenerated, CategoryValue, ActivityStatusValue, OperationNameValue,
  # CorrelationId, _ResourceId. Caller, claims, ResourceId, SubscriptionId,
  # and _ResourceId itself stay out of the result.
  # In this workspace OperationId and Resource were empty, so one write or
  # delete is one CorrelationId + OperationNameValue + resource name.
  # The name is the last segment of _ResourceId. A subscription-only id
  # becomes "(subscription)" so the subscription id never reaches the email.
  # Recent is a list of objects (time, operation, resource), not a flat string.
  # print always returns one row, so a quiet month still has a total of 0.
  # `time` is a Kusto Query Language type keyword, so the projected column
  # is changedAt. Live test 24 Dec 2026: `project time = TimeGenerated`
  # failed with SyntaxError SYN0002.
  changes_query = <<-QUERY
    let changes =
        AzureActivity
        | where TimeGenerated >= startofmonth(now())
        | where CategoryValue == "Administrative"
        | where ActivityStatusValue in ("Success", "Succeeded")
        | where OperationNameValue endswith "/write" or OperationNameValue endswith "/delete"
        | extend ResourceIdParts = split(_ResourceId, "/")
        | extend Resource = iff(array_length(ResourceIdParts) <= 3 or isempty(tostring(ResourceIdParts[(-1)])), "(subscription)", tostring(ResourceIdParts[(-1)]))
        | summarize TimeGenerated = max(TimeGenerated) by CorrelationId, OperationNameValue, Resource;
    let recent =
        changes
        | top 10 by TimeGenerated desc
        | project changedAt = TimeGenerated, operation = OperationNameValue, resource = Resource;
    print Total = toscalar(changes | count),
          Recent = todynamic(toscalar(recent | summarize make_list(pack("time", changedAt, "operation", operation, "resource", resource))))
  QUERY
}
