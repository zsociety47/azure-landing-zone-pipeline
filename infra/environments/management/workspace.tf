# Platform log workspace. The daily cap is 0.1 GB so a noisy lab
# cannot run up a bill. Retention is 30 days.

resource "azurerm_log_analytics_workspace" "platform" {
  name                = "log-platform-${var.name_suffix}"
  location            = data.azurerm_resource_group.platform.location
  resource_group_name = data.azurerm_resource_group.platform.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.1
  tags                = local.tags
}
