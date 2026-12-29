# Machine groups allow outbound TCP 443 so the packet can reach the
# firewall. A company would deny that traffic on the group as well
# and accept that the firewall never sees it.
# Azure's built-in AllowVNetInBound rule admits every range in the
# VirtualNetwork tag, and the spoke routes put the other wing in that
# tag. Explicit inbound Deny rules below sit ahead of that built-in rule.

resource "azurerm_network_security_group" "records" {
  name                = "nsg-records"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_network_security_group" "reporting" {
  name                = "nsg-reporting"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_network_security_group" "records_store" {
  name                = "nsg-records-store"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags
}

# Accepted: outbound TCP 443 to Internet so the packet can reach the
# firewall. The firewall blocks and logs. A company would deny this on
# the network security group as well.
#trivy:ignore:AVD-AZU-0051
resource "azurerm_network_security_rule" "records_outbound_internet" {
  name                        = "allow-outbound-443-internet"
  priority                    = 100
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.records_workload_prefix
  destination_address_prefix  = "Internet"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.records.name
}

resource "azurerm_network_security_rule" "records_outbound_reporting" {
  name                        = "allow-outbound-443-reporting"
  priority                    = 110
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.records_workload_prefix
  destination_address_prefix  = local.reporting_prefix
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.records.name
}

resource "azurerm_network_security_rule" "records_outbound_store" {
  name                        = "allow-outbound-443-store"
  priority                    = 120
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.records_workload_prefix
  destination_address_prefix  = local.records_store_prefix
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.records.name
}

# Same outbound opening as nsg-records. The firewall is the deny.
#trivy:ignore:AVD-AZU-0051
resource "azurerm_network_security_rule" "reporting_outbound_internet" {
  name                        = "allow-outbound-443-internet"
  priority                    = 100
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.reporting_workload_prefix
  destination_address_prefix  = "Internet"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.reporting.name
}

resource "azurerm_network_security_rule" "reporting_outbound_records" {
  name                        = "allow-outbound-443-records"
  priority                    = 110
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.reporting_workload_prefix
  destination_address_prefix  = local.records_prefix
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.reporting.name
}

resource "azurerm_network_security_rule" "store_inbound_records" {
  name                        = "allow-inbound-443-records"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = local.records_workload_prefix
  destination_address_prefix  = local.records_store_prefix
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.records_store.name
}

resource "azurerm_network_security_rule" "records_inbound_deny_reporting" {
  name                        = "deny-inbound-reporting"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = local.reporting_prefix
  destination_address_prefix  = "*"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.records.name
}

resource "azurerm_network_security_rule" "reporting_inbound_deny_records" {
  name                        = "deny-inbound-records"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = local.records_prefix
  destination_address_prefix  = "*"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.reporting.name
}

# Lower priority number runs first, so the records allow above wins.
resource "azurerm_network_security_rule" "store_inbound_deny_vnet" {
  name                        = "deny-inbound-vnet"
  priority                    = 4000
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "VirtualNetwork"
  destination_address_prefix  = "*"
  resource_group_name         = data.azurerm_resource_group.lab.name
  network_security_group_name = azurerm_network_security_group.records_store.name
}

resource "azurerm_subnet_network_security_group_association" "records" {
  subnet_id                 = azurerm_subnet.records.id
  network_security_group_id = azurerm_network_security_group.records.id
}

resource "azurerm_subnet_network_security_group_association" "reporting" {
  subnet_id                 = azurerm_subnet.reporting.id
  network_security_group_id = azurerm_network_security_group.reporting.id
}

resource "azurerm_subnet_network_security_group_association" "records_store" {
  subnet_id                 = azurerm_subnet.records_store.id
  network_security_group_id = azurerm_network_security_group.records_store.id
}
