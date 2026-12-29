# Read the lab group. The labs root creates it. This root does not.

data "azurerm_resource_group" "lab" {
  name = "rg-network-${var.name_suffix}"
}
