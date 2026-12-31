# Read the lab group. The labs root creates it and the copies group.
# This root does not create either group. The copies group name is
# built in locals so apply does not need a read on that group.

data "azurerm_client_config" "current" {}

data "azurerm_resource_group" "lab" {
  name = "rg-disk-${var.name_suffix}"
}
