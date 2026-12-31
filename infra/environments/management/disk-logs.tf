# Vault logs stay off until the disk vault exists and the switch is on.
# The vault id is built from names so this root can plan before the
# disk lab exists. A company would leave the logs on.

locals {
  disk_vault_id = "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/rg-disk-${var.name_suffix}/providers/Microsoft.DataProtection/backupVaults/bvault-disk"
}

resource "azurerm_monitor_diagnostic_setting" "disk_vault" {
  count = var.disk_vault_logs_enabled ? 1 : 0

  name                           = "diag-bvault-disk-${var.name_suffix}"
  target_resource_id             = local.disk_vault_id
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.platform.id
  log_analytics_destination_type = "Dedicated"

  enabled_log {
    category = "CoreAzureBackup"
  }

  enabled_log {
    category = "AddonAzureBackupJobs"
  }

  enabled_log {
    category = "AddonAzureBackupPolicy"
  }

  enabled_log {
    category = "AddonAzureBackupProtectedInstance"
  }
}
