# Read the lab group and the runtime identity. The platform workspace
# is not read: no lab identity can read rg-platform-zeon01. Its id is
# built from the subscription and names.

data "azurerm_client_config" "current" {}

data "azurerm_resource_group" "lab" {
  name = "rg-uptime-${var.name_suffix}"
}

data "azurerm_user_assigned_identity" "uptime" {
  name                = "uami-uptime"
  resource_group_name = data.azurerm_resource_group.lab.name
}
