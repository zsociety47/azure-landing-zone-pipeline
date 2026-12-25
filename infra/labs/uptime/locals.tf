# expires-on comes from the lab list, so it is not typed twice.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.uptime.expires_on
  }

  host_storage_account_name = "stuptimehost${var.name_suffix}"
  page_storage_account_name = "stuptimepage${var.name_suffix}"
  deployment_container_name = "deployment"
  function_app_name         = "func-uptime-${var.name_suffix}"
  service_plan_name         = "asp-uptime-${var.name_suffix}"
  insights_name             = "appi-uptime-${var.name_suffix}"
  action_group_name         = "ag-uptime-${var.name_suffix}"
  page_down_alert_name      = "alert-uptime-page-down"
  checks_stopped_alert_name = "alert-uptime-checks-stopped"
  web_test_name             = "webtest-uptime-page"
  web_test_alert_name       = "alert-uptime-webtest"
  expected_page_words       = "Clinic status: open"

  platform_workspace_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.OperationalInsights/workspaces/log-platform-${var.name_suffix}"

  # One structured line per target. The query names the target.
  page_down_query = <<-QUERY
    AppTraces
    | where TimeGenerated > ago(5m)
    | where Message startswith "UPTIME_CHECK "
    | extend payload = parse_json(trim_start("UPTIME_CHECK ", Message))
    | where tobool(payload.ok) == false
    | project TimeGenerated, target = tostring(payload.target), reason = tostring(payload.reason), status = toint(payload.status)
  QUERY

  # Empty AppTraces still yields Checks = 0, so a silent function fires.
  checks_stopped_query = <<-QUERY
    print Checks = toscalar(
        AppTraces
        | where TimeGenerated > ago(15m)
        | where Message startswith "UPTIME_CHECK "
        | summarize count()
    )
    | where Checks == 0
  QUERY
}
