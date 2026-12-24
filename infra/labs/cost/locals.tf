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

  cost_text = "@{if(empty(body('Query_cost')?['properties']?['rows']), 'No cost rows for this month.', string(take(body('Query_cost')?['properties']?['rows'], 5)))}"

  # AzureActivity columns from the Microsoft table reference:
  # TimeGenerated, CategoryValue, ActivityStatusValue, OperationNameValue,
  # Resource, OperationId. Caller, claims, ResourceId, and SubscriptionId
  # stay out of the result.
  # One row per OperationId, because one write or delete can emit several
  # status events. print always returns one row, so a quiet month still
  # has a total of 0.
  changes_query = <<-QUERY
    let changes =
        AzureActivity
        | where TimeGenerated >= startofmonth(now())
        | where CategoryValue == "Administrative"
        | where ActivityStatusValue in ("Success", "Succeeded")
        | where OperationNameValue endswith "/write" or OperationNameValue endswith "/delete"
        | summarize TimeGenerated = max(TimeGenerated),
                    OperationNameValue = take_any(OperationNameValue),
                    Resource = take_any(Resource)
            by OperationId;
    let recent =
        changes
        | top 10 by TimeGenerated desc
        | project TimeGenerated, OperationNameValue, Resource;
    print Total = toscalar(changes | count),
          Recent = tostring(toscalar(recent | summarize make_list(pack_array(TimeGenerated, OperationNameValue, Resource))))
  QUERY

  changes_text = "@{if(equals(body('Query_changes')?['tables']?[0]?['rows']?[0]?[0], 0), 'No successful writes or deletes since the 1st.', concat('Changes since the 1st: ', string(body('Query_changes')?['tables']?[0]?['rows']?[0]?[0]), ' total.', decodeUriComponent('%0A'), string(body('Query_changes')?['tables']?[0]?['rows']?[0]?[1])))}"
}
