# The platform group already exists. Read it here.
# Do not read the platform root's state.

data "azurerm_resource_group" "platform" {
  name = var.resource_group_name
}

data "azurerm_subscription" "current" {}
