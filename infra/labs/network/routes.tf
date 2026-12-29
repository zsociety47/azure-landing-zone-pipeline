# Route tables stay when the firewall is off. They hold no user-defined
# route in that state, so nothing points at a missing next hop.

resource "azurerm_route_table" "records" {
  name                          = "rt-records"
  location                      = data.azurerm_resource_group.lab.location
  resource_group_name           = data.azurerm_resource_group.lab.name
  bgp_route_propagation_enabled = false
  tags                          = local.tags
}

resource "azurerm_route_table" "reporting" {
  name                          = "rt-reporting"
  location                      = data.azurerm_resource_group.lab.location
  resource_group_name           = data.azurerm_resource_group.lab.name
  bgp_route_propagation_enabled = false
  tags                          = local.tags
}

resource "azurerm_route" "records_default" {
  count                  = local.firewall_count
  name                   = "default-via-firewall"
  resource_group_name    = data.azurerm_resource_group.lab.name
  route_table_name       = azurerm_route_table.records.name
  address_prefix         = "0.0.0.0/0"
  next_hop_type          = "VirtualAppliance"
  next_hop_in_ip_address = azurerm_firewall.hub[0].ip_configuration[0].private_ip_address
}

resource "azurerm_route" "records_to_reporting" {
  count                  = local.firewall_count
  name                   = "reporting-via-firewall"
  resource_group_name    = data.azurerm_resource_group.lab.name
  route_table_name       = azurerm_route_table.records.name
  address_prefix         = local.reporting_prefix
  next_hop_type          = "VirtualAppliance"
  next_hop_in_ip_address = azurerm_firewall.hub[0].ip_configuration[0].private_ip_address
}

resource "azurerm_route" "reporting_default" {
  count                  = local.firewall_count
  name                   = "default-via-firewall"
  resource_group_name    = data.azurerm_resource_group.lab.name
  route_table_name       = azurerm_route_table.reporting.name
  address_prefix         = "0.0.0.0/0"
  next_hop_type          = "VirtualAppliance"
  next_hop_in_ip_address = azurerm_firewall.hub[0].ip_configuration[0].private_ip_address
}

resource "azurerm_route" "reporting_to_records" {
  count                  = local.firewall_count
  name                   = "records-via-firewall"
  resource_group_name    = data.azurerm_resource_group.lab.name
  route_table_name       = azurerm_route_table.reporting.name
  address_prefix         = local.records_prefix
  next_hop_type          = "VirtualAppliance"
  next_hop_in_ip_address = azurerm_firewall.hub[0].ip_configuration[0].private_ip_address
}

resource "azurerm_subnet_route_table_association" "records" {
  subnet_id      = azurerm_subnet.records.id
  route_table_id = azurerm_route_table.records.id
}

resource "azurerm_subnet_route_table_association" "reporting" {
  subnet_id      = azurerm_subnet.reporting.id
  route_table_id = azurerm_route_table.reporting.id
}
