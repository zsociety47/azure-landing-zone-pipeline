# Azure SQL server with Microsoft Entra sign-in only. The admin is
# id-sqladmin-inventory. Password sign-in stays off.
# Firewall: Allow Azure services (0.0.0.0). Accepted risk: any Azure
# resource can reach the server, so password sign-in stays off.

# This lab is torn down on purpose, so prevent_destroy stays off.
resource "azurerm_mssql_server" "inventory" { # tflint-ignore: azurerm_resources_missing_prevent_destroy
  name                          = local.sql_server_name
  resource_group_name           = data.azurerm_resource_group.lab.name
  location                      = data.azurerm_resource_group.lab.location
  version                       = "12.0"
  minimum_tls_version           = "1.2"
  public_network_access_enabled = true
  tags                          = local.tags

  azuread_administrator {
    login_username              = data.azurerm_user_assigned_identity.sql_admin.name
    object_id                   = data.azurerm_user_assigned_identity.sql_admin.principal_id
    azuread_authentication_only = true
  }
}

# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_mssql_database" "inventory" {
  name      = local.sql_database_name
  server_id = azurerm_mssql_server.inventory.id
  sku_name  = "Basic"
  tags      = local.tags
}

resource "azurerm_mssql_firewall_rule" "azure_services" {
  name             = "AllowAzureServices"
  server_id        = azurerm_mssql_server.inventory.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}
