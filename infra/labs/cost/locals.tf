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
