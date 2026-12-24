# ag-cost-logic calls logic-cost. Common alert schema is on.
# The callback URL comes from the trigger. It is not written here.

resource "azurerm_monitor_action_group" "logic" {
  name                = "ag-cost-logic"
  resource_group_name = data.azurerm_resource_group.lab.name
  short_name          = "costlogic"

  logic_app_receiver {
    name                    = "logic-cost"
    resource_id             = azurerm_logic_app_workflow.cost.id
    callback_url            = azurerm_logic_app_trigger_http_request.budget_alert.callback_url
    use_common_alert_schema = true
  }

  tags = local.tags
}

# Decision 49: failed-run alert emails through ag-platform.
# Untested: whether a lab alert may use the platform action group.
resource "azurerm_monitor_metric_alert" "logic_failed" {
  name                = "alert-logic-cost-failed"
  resource_group_name = data.azurerm_resource_group.lab.name
  scopes              = [azurerm_logic_app_workflow.cost.id]
  description         = "logic-cost had a failed run."
  severity            = 3

  criteria {
    metric_namespace = "Microsoft.Logic/workflows"
    metric_name      = "RunsFailed"
    aggregation      = "Total"
    operator         = "GreaterThan"
    threshold        = 0
  }

  action {
    action_group_id = local.platform_action_group_id
  }

  tags = local.tags
}

# Same failed-run watch as logic-cost, on the daily workflow.
resource "azurerm_monitor_metric_alert" "logic_daily_failed" {
  name                = "alert-logic-cost-daily-failed"
  resource_group_name = data.azurerm_resource_group.lab.name
  scopes              = [azurerm_logic_app_workflow.daily.id]
  description         = "logic-cost-daily had a failed run."
  severity            = 3

  criteria {
    metric_namespace = "Microsoft.Logic/workflows"
    metric_name      = "RunsFailed"
    aggregation      = "Total"
    operator         = "GreaterThan"
    threshold        = 0
  }

  action {
    action_group_id = local.platform_action_group_id
  }

  tags = local.tags
}
