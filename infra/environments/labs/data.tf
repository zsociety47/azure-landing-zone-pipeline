# Read existing platform pieces. Do not read another root's state.

data "azurerm_subscription" "current" {}

data "azurerm_storage_account" "lab_state" {
  name                = var.lab_state_storage_account_name
  resource_group_name = var.lab_state_resource_group_name
}

data "azurerm_user_assigned_identity" "teardown" {
  name                = var.teardown_identity_name
  resource_group_name = var.resource_group_name
}

data "azurerm_role_definition" "teardown" {
  name  = var.teardown_role_name
  scope = data.azurerm_subscription.current.id
}

data "azurerm_role_definition" "callback_url" {
  name  = var.callback_url_role_name
  scope = data.azurerm_subscription.current.id
}

data "azurerm_role_definition" "app_settings_read" {
  name  = var.app_settings_read_role_name
  scope = data.azurerm_subscription.current.id
}

data "azurerm_role_definition" "platform_links" {
  name  = var.platform_links_role_name
  scope = data.azurerm_subscription.current.id
}

data "azurerm_role_definition" "network_teardown" {
  name  = var.network_teardown_role_name
  scope = data.azurerm_subscription.current.id
}
