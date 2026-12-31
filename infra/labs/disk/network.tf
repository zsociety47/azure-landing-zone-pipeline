# One test network. Default outbound access is off. The NAT gateway
# is the only outbound path. A company would route through a central
# hub firewall with tighter filtering and flow logs.

resource "azurerm_virtual_network" "disk" {
  name                = "vnet-disk"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  address_space       = [local.disk_prefix]
  tags                = local.tags
}

resource "azurerm_subnet" "disk" {
  name                            = "snet-disk"
  resource_group_name             = data.azurerm_resource_group.lab.name
  virtual_network_name            = azurerm_virtual_network.disk.name
  address_prefixes                = [local.disk_subnet]
  default_outbound_access_enabled = false
}

resource "azurerm_public_ip" "disk" {
  name                = "pip-disk"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  allocation_method   = "Static"
  sku                 = "Standard"
  tags                = local.tags
}

resource "azurerm_nat_gateway" "disk" {
  name                    = "ng-disk"
  location                = data.azurerm_resource_group.lab.location
  resource_group_name     = data.azurerm_resource_group.lab.name
  sku_name                = "Standard"
  idle_timeout_in_minutes = 10
  tags                    = local.tags
}

resource "azurerm_nat_gateway_public_ip_association" "disk" {
  nat_gateway_id       = azurerm_nat_gateway.disk.id
  public_ip_address_id = azurerm_public_ip.disk.id
}

resource "azurerm_subnet_nat_gateway_association" "disk" {
  subnet_id      = azurerm_subnet.disk.id
  nat_gateway_id = azurerm_nat_gateway.disk.id
}
