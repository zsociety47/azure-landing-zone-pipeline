# Failed-run alert emails through ag-platform. Same pattern as the cost lab.
resource "azurerm_monitor_metric_alert" "logic_daily_failed" {
  name                = "alert-logic-backup-daily-failed"
  resource_group_name = data.azurerm_resource_group.lab.name
  scopes              = [azurerm_logic_app_workflow.daily.id]
  description         = "logic-backup-daily had a failed run."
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

# Scoped to the storage account so the apply identity needs no workspace role.
# skip_query_validation lets the rule exist before any blob logs arrive.
# The query prints Uploads = 0 when the table is empty, so a quiet day fires.
# auto_mitigation_enabled makes the alert stateful, so it notifies once
# until uploads resume. AzureRM 5.10 allows this with skip_query_validation.
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "uploads_stopped" {
  name                = "alert-backup-uploads-stopped"
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location

  evaluation_frequency    = "PT1H"
  window_duration         = "P1D"
  scopes                  = [azurerm_storage_account.files.id]
  severity                = 3
  description             = "No successful backup upload in the last 24 hours."
  display_name            = "alert-backup-uploads-stopped"
  enabled                 = true
  skip_query_validation   = true
  auto_mitigation_enabled = true

  criteria {
    query                   = local.uploads_stopped_query
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0

    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }

  action {
    action_groups = [local.platform_action_group_id]
  }

  tags = local.tags
}
