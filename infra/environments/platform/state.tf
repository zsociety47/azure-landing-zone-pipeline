# Existing state account. This root reads it. It does not create it.
# Layer 0 is the copy of the code that describes the account.

data "azurerm_resource_group" "state" {
  name = var.state_resource_group_name
}

data "azurerm_storage_account" "state" {
  name                = var.state_storage_account_name
  resource_group_name = data.azurerm_resource_group.state.name
}

data "azurerm_storage_container" "state" {
  name               = var.state_container_name
  storage_account_id = data.azurerm_storage_account.state.id
}

data "azurerm_subscription" "current" {}
