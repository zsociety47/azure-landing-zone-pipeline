# Hub and two wings. The wings peer to the hub only.
# Every subnet turns default outbound access off. With the firewall
# off there is then no outbound path.

resource "azurerm_virtual_network" "hub" {
  name                = "vnet-hub"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  address_space       = [local.hub_prefix]
  tags                = local.tags
}

resource "azurerm_virtual_network" "records" {
  name                = "vnet-records"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  address_space       = [local.records_prefix]
  tags                = local.tags
}

resource "azurerm_virtual_network" "reporting" {
  name                = "vnet-reporting"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  address_space       = [local.reporting_prefix]
  tags                = local.tags
}

resource "azurerm_subnet" "firewall" {
  name                            = "AzureFirewallSubnet"
  resource_group_name             = data.azurerm_resource_group.lab.name
  virtual_network_name            = azurerm_virtual_network.hub.name
  address_prefixes                = [local.firewall_prefix]
  default_outbound_access_enabled = false
}

resource "azurerm_subnet" "firewall_management" {
  name                            = "AzureFirewallManagementSubnet"
  resource_group_name             = data.azurerm_resource_group.lab.name
  virtual_network_name            = azurerm_virtual_network.hub.name
  address_prefixes                = [local.firewall_mgmt_prefix]
  default_outbound_access_enabled = false
}

resource "azurerm_subnet" "records" {
  name                            = "snet-records"
  resource_group_name             = data.azurerm_resource_group.lab.name
  virtual_network_name            = azurerm_virtual_network.records.name
  address_prefixes                = [local.records_workload_prefix]
  default_outbound_access_enabled = false
}

resource "azurerm_subnet" "records_store" {
  name                              = "snet-records-store"
  resource_group_name               = data.azurerm_resource_group.lab.name
  virtual_network_name              = azurerm_virtual_network.records.name
  address_prefixes                  = [local.records_store_prefix]
  default_outbound_access_enabled   = false
  private_endpoint_network_policies = "Enabled"
}

resource "azurerm_subnet" "reporting" {
  name                            = "snet-reporting"
  resource_group_name             = data.azurerm_resource_group.lab.name
  virtual_network_name            = azurerm_virtual_network.reporting.name
  address_prefixes                = [local.reporting_workload_prefix]
  default_outbound_access_enabled = false
}

resource "azurerm_virtual_network_peering" "records_to_hub" {
  name                         = "peer-records-hub"
  resource_group_name          = data.azurerm_resource_group.lab.name
  virtual_network_name         = azurerm_virtual_network.records.name
  remote_virtual_network_id    = azurerm_virtual_network.hub.id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
}

resource "azurerm_virtual_network_peering" "hub_to_records" {
  name                         = "peer-hub-records"
  resource_group_name          = data.azurerm_resource_group.lab.name
  virtual_network_name         = azurerm_virtual_network.hub.name
  remote_virtual_network_id    = azurerm_virtual_network.records.id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
}

resource "azurerm_virtual_network_peering" "reporting_to_hub" {
  name                         = "peer-reporting-hub"
  resource_group_name          = data.azurerm_resource_group.lab.name
  virtual_network_name         = azurerm_virtual_network.reporting.name
  remote_virtual_network_id    = azurerm_virtual_network.hub.id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
}

resource "azurerm_virtual_network_peering" "hub_to_reporting" {
  name                         = "peer-hub-reporting"
  resource_group_name          = data.azurerm_resource_group.lab.name
  virtual_network_name         = azurerm_virtual_network.hub.name
  remote_virtual_network_id    = azurerm_virtual_network.reporting.id
  allow_virtual_network_access = true
  allow_forwarded_traffic      = true
}
