# Failed backup job emails through ag-platform. Same pattern as the
# backup lab. skip_metric_validation lets the rule exist before the
# vault has emitted BackupHealthEvent. Disk backup metric support
# is not yet verified.

resource "azurerm_monitor_metric_alert" "backup_failed" {
  name                = "alert-disk-backup-failed"
  resource_group_name = data.azurerm_resource_group.lab.name
  scopes              = [azurerm_data_protection_backup_vault.disk.id]
  description         = "A disk backup job failed."
  severity            = 3

  criteria {
    metric_namespace       = "Microsoft.DataProtection/backupVaults"
    metric_name            = "BackupHealthEvent"
    aggregation            = "Count"
    operator               = "GreaterThan"
    threshold              = 0
    skip_metric_validation = true

    dimension {
      name     = "healthStatus"
      operator = "Include"
      values = [
        "Transient Unhealthy",
        "Persistent Unhealthy",
        "Transient Degraded",
        "Persistent Degraded",
      ]
    }
  }

  action {
    action_group_id = local.platform_action_group_id
  }

  tags = local.tags
}
