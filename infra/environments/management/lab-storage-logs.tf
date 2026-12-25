# Off until a later pull request adds an entry. One diagnostic setting
# per listed account, on the blob service, into this root's workspace.
# Dedicated tables so queries read StorageBlobLogs.

resource "azurerm_monitor_diagnostic_setting" "lab_storage" {
  for_each = local.lab_storage_blob_ids

  name                           = "diag-${split("/", each.key)[0]}-blob-${var.name_suffix}"
  target_resource_id             = each.value
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.platform.id
  log_analytics_destination_type = "Dedicated"

  enabled_log {
    category = "StorageRead"
  }

  enabled_log {
    category = "StorageWrite"
  }

  enabled_log {
    category = "StorageDelete"
  }
}
