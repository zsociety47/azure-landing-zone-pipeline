# Read the lab group, the runtime identity, and the SQL admin identity.
# The Outlook connection and the platform action group are not read:
# no lab identity can read rg-platform-zeon01. Their ids are built
# from the subscription and names.

data "azurerm_client_config" "current" {}

data "azurerm_resource_group" "lab" {
  name = "rg-inventory-${var.name_suffix}"
}

data "azurerm_user_assigned_identity" "inventory" {
  name                = "uami-inventory"
  resource_group_name = data.azurerm_resource_group.lab.name
}

data "azurerm_user_assigned_identity" "sql_admin" {
  name                = "id-sqladmin-inventory"
  resource_group_name = data.azurerm_resource_group.lab.name
}
