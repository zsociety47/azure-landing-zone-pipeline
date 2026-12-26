# Dead-lettered sales email through ag-platform. Same pattern as the
# backup and cost failed-run alerts. Maximum above 0 means at least
# one message is waiting in the dead-letter queue.

resource "azurerm_monitor_metric_alert" "deadletter" {
  name                = local.deadletter_alert_name
  resource_group_name = data.azurerm_resource_group.lab.name
  scopes              = [azurerm_servicebus_namespace.inventory.id]
  description         = "sbq-sales has a dead-lettered message."
  severity            = 2

  criteria {
    metric_namespace = "Microsoft.ServiceBus/namespaces"
    metric_name      = "DeadletteredMessages"
    aggregation      = "Maximum"
    operator         = "GreaterThan"
    threshold        = 0

    dimension {
      name     = "EntityName"
      operator = "Include"
      values   = [azurerm_servicebus_queue.sales.name]
    }
  }

  action {
    action_group_id = local.platform_action_group_id
  }

  tags = local.tags
}
