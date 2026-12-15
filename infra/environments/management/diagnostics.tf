# Subscription activity log, into the workspace above.
# The name stays off diag-cost-zeon01. That old setting is removed
# by hand after this one is confirmed. enabled_log only.

resource "azurerm_monitor_diagnostic_setting" "activity" {
  name                       = "diag-activity-${var.name_suffix}"
  target_resource_id         = data.azurerm_subscription.current.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.platform.id

  dynamic "enabled_log" {
    for_each = local.activity_log_categories
    content {
      category = enabled_log.value
    }
  }
}
