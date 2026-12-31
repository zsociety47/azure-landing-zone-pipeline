# Nothing inbound. Outbound TCP 443 to AzureCloud so Run Command can
# return results. A company would not allow the whole AzureCloud tag.

resource "azurerm_network_security_group" "disk" {
  name                = "nsg-disk"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_network_security_rule" "outbound_azurecloud" {
  name                        = "allow-outbound-443-azurecloud"
  priority                    = 100
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.disk_subnet
  destination_address_prefix  = "AzureCloud"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.disk.name
}

resource "azurerm_network_security_rule" "outbound_deny" {
  name                        = "deny-outbound-other"
  priority                    = 4000
  direction                   = "Outbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "*"
  destination_address_prefix  = "*"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.disk.name
}

resource "azurerm_subnet_network_security_group_association" "disk" {
  subnet_id                 = azurerm_subnet.disk.id
  network_security_group_id = azurerm_network_security_group.disk.id
}
