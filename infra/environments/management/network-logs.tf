# Flow logs turn on through network-logs.auto.tfvars.json after the
# network lab exists. Firewall logs stay off until the proof session.
# A company would change those switches in a reviewed pull request and
# leave the logs on. Ids are built from names so this root can plan
# before the network lab exists. id-platform creates and deletes the
# flow logs. The lab apply identity cannot write NetworkWatcherRG.
# Flow log storage keeps shared keys on so Network Watcher can write.
# A company would use a managed identity.

locals {
  network_group_name = "rg-network-${var.name_suffix}"
  flow_storage_id    = "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/${local.network_group_name}/providers/Microsoft.Storage/storageAccounts/stflow${var.name_suffix}"
  firewall_id        = "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/${local.network_group_name}/providers/Microsoft.Network/azureFirewalls/afw-hub"

  network_flow_targets = var.network_flow_logs_enabled ? {
    hub       = "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/${local.network_group_name}/providers/Microsoft.Network/virtualNetworks/vnet-hub"
    records   = "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/${local.network_group_name}/providers/Microsoft.Network/virtualNetworks/vnet-records"
    reporting = "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/${local.network_group_name}/providers/Microsoft.Network/virtualNetworks/vnet-reporting"
  } : {}
}

resource "azurerm_network_watcher_flow_log" "network" {
  for_each = local.network_flow_targets

  name                 = "fl-vnet-${each.key}"
  network_watcher_name = "NetworkWatcher_eastus"
  resource_group_name  = "NetworkWatcherRG"
  target_resource_id   = each.value
  storage_account_id   = local.flow_storage_id
  enabled              = true
  version              = 2

  retention_policy {
    enabled = true
    days    = 7
  }
}

# Dedicated tables so AZFWNetworkRule and AZFWApplicationRule fill.
# The older AzureDiagnostics table would leave those queries empty.
resource "azurerm_monitor_diagnostic_setting" "firewall" {
  count = var.network_firewall_logs_enabled ? 1 : 0

  name                           = "diag-afw-hub-${var.name_suffix}"
  target_resource_id             = local.firewall_id
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.platform.id
  log_analytics_destination_type = "Dedicated"

  # These categories fill the AZFW tables the proofs query. The older
  # AzureFirewall names fill only AzureDiagnostics.
  enabled_log {
    category = "AZFWNetworkRule"
  }

  enabled_log {
    category = "AZFWApplicationRule"
  }
}
