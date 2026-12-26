# expires-on comes from the lab list, so it is not typed twice.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.inventory.expires_on
  }

  host_storage_account_name = "stinventoryhost${var.name_suffix}"
  deployment_container_name = "deployment"
  function_app_name         = "func-inventory-${var.name_suffix}"
  function_plan_name        = "asp-inventory-${var.name_suffix}"
  web_app_name              = "app-inventory-${var.name_suffix}"
  web_plan_name             = "asp-inventory-web-${var.name_suffix}"
  insights_name             = "appi-inventory-${var.name_suffix}"
  sql_server_name           = "sql-inventory-${var.name_suffix}"
  sql_database_name         = "sqldb-inventory"
  servicebus_namespace_name = "sbns-inventory-${var.name_suffix}"
  sales_queue_name          = "sbq-sales"
  openai_account_name       = "oai-inventory-${var.name_suffix}"
  openai_deployment_name    = "gpt-54-mini"
  logic_app_name            = "logic-inventory"
  deadletter_alert_name     = "alert-inventory-deadletter"

  platform_workspace_id    = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.OperationalInsights/workspaces/log-platform-${var.name_suffix}"
  outlook_connection_id    = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.Web/connections/${var.outlook_connection_name}"
  outlook_managed_api_id   = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/providers/Microsoft.Web/locations/${data.azurerm_resource_group.lab.location}/managedApis/outlook"
  platform_action_group_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/microsoft.insights/actionGroups/ag-platform-${var.name_suffix}"
}
