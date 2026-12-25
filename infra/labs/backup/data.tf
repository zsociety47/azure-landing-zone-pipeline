# Read the lab group and the runtime identity. The Outlook connection
# and the platform action group are not read: no lab identity can read
# rg-platform-zeon01. Their ids are built from the subscription and names.

data "azurerm_client_config" "current" {}

data "azurerm_resource_group" "lab" {
  name = "rg-backup-${var.name_suffix}"
}

data "azurerm_user_assigned_identity" "backup" {
  name                = "uami-backup"
  resource_group_name = data.azurerm_resource_group.lab.name
}

locals {
  outlook_connection_id    = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.Web/connections/${var.outlook_connection_name}"
  outlook_managed_api_id   = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/providers/Microsoft.Web/locations/${data.azurerm_resource_group.lab.location}/managedApis/outlook"
  platform_action_group_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/microsoft.insights/actionGroups/ag-platform-${var.name_suffix}"
}
