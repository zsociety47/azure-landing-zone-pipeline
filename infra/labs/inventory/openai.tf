# Azure OpenAI account. Local auth off. Custom subdomain is required
# for Microsoft Entra sign-in. GPT-5.4 mini, data zone, small capacity.

resource "azurerm_cognitive_account" "inventory" {
  name                  = local.openai_account_name
  location              = data.azurerm_resource_group.lab.location
  resource_group_name   = data.azurerm_resource_group.lab.name
  kind                  = "OpenAI"
  sku_name              = "S0"
  custom_subdomain_name = local.openai_account_name
  local_auth_enabled    = false
  tags                  = local.tags
}

resource "azurerm_cognitive_deployment" "mini" {
  name                 = local.openai_deployment_name
  cognitive_account_id = azurerm_cognitive_account.inventory.id

  model {
    format  = "OpenAI"
    name    = "gpt-5.4-mini"
    version = "2026-03-17"
  }

  sku {
    name     = "DataZoneStandard"
    capacity = 10
  }
}
