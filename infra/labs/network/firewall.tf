# Basic firewall, on only for a proof session. A company would run
# Standard or Premium and leave it on. Off means these resources are
# not created. The two firewall subnets stay.

resource "azurerm_public_ip" "firewall" {
  count               = local.firewall_count
  name                = "pip-afw-hub"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  allocation_method   = "Static"
  sku                 = "Standard"
  tags                = local.tags
}

resource "azurerm_public_ip" "firewall_management" {
  count               = local.firewall_count
  name                = "pip-afw-mgmt-hub"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  allocation_method   = "Static"
  sku                 = "Standard"
  tags                = local.tags
}

# No dns block: the Basic tier has no DNS proxy and uses Azure DNS only.
resource "azurerm_firewall_policy" "hub" {
  count               = local.firewall_count
  name                = "afwp-hub"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  sku                 = "Basic"
  tags                = local.tags
}

resource "azurerm_firewall_policy_rule_collection_group" "hub" {
  count              = local.firewall_count
  name               = "rcg-hub"
  firewall_policy_id = azurerm_firewall_policy.hub[0].id
  priority           = 200

  application_rule_collection {
    name     = "allow-approved-site"
    priority = 200
    action   = "Allow"

    rule {
      name              = "allow-microsoft"
      source_addresses  = [local.records_workload_prefix, local.reporting_workload_prefix]
      destination_fqdns = ["www.microsoft.com"]

      protocols {
        type = "Https"
        port = 443
      }
    }
  }

  application_rule_collection {
    name     = "deny-unapproved-site"
    priority = 300
    action   = "Deny"

    rule {
      name              = "deny-example"
      source_addresses  = [local.records_workload_prefix, local.reporting_workload_prefix]
      destination_fqdns = ["example.com"]

      protocols {
        type = "Https"
        port = 443
      }
    }
  }

  # Network rules run before application rules. This AzureCloud allow
  # lets Run Command return results, and it also lets any Azure-hosted
  # site through without the site filter. A company would not allow the
  # whole AzureCloud tag, or would put the site filter first.
  network_rule_collection {
    name     = "allow-run-command"
    priority = 400
    action   = "Allow"

    rule {
      name                  = "allow-azurecloud-443"
      protocols             = ["TCP"]
      source_addresses      = [local.records_workload_prefix, local.reporting_workload_prefix]
      destination_addresses = ["AzureCloud"]
      destination_ports     = ["443"]
    }
  }

  network_rule_collection {
    name     = "deny-other-wing"
    priority = 500
    action   = "Deny"

    rule {
      name                  = "deny-records-to-reporting"
      protocols             = ["TCP"]
      source_addresses      = [local.records_workload_prefix]
      destination_addresses = [local.reporting_prefix]
      destination_ports     = ["443"]
    }

    rule {
      name                  = "deny-reporting-to-records"
      protocols             = ["TCP"]
      source_addresses      = [local.reporting_workload_prefix]
      destination_addresses = [local.records_prefix]
      destination_ports     = ["443"]
    }
  }
}

resource "azurerm_firewall" "hub" {
  count               = local.firewall_count
  name                = "afw-hub"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  sku_name            = "AZFW_VNet"
  sku_tier            = "Basic"
  firewall_policy_id  = azurerm_firewall_policy.hub[0].id
  tags                = local.tags

  ip_configuration {
    name                 = "ipconfig"
    subnet_id            = azurerm_subnet.firewall.id
    public_ip_address_id = azurerm_public_ip.firewall[0].id
  }

  management_ip_configuration {
    name                 = "mgmt-ipconfig"
    subnet_id            = azurerm_subnet.firewall_management.id
    public_ip_address_id = azurerm_public_ip.firewall_management[0].id
  }
}
