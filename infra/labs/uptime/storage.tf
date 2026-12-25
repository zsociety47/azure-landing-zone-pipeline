# Two accounts: host and deployment for the function, and a separate
# test page. Shared keys off on both. Public blob access stays off;
# the static website still serves $web over its own endpoint.

# Accepted risk, same as the backup account: no network rules, so the
# network default is Allow. Callers are a laptop, the function, and
# later the web test, and their addresses change. Access to write still
# needs Microsoft Entra sign-in and an Azure role. Made-up page only.
#trivy:ignore:AVD-AZU-0012
resource "azurerm_storage_account" "host" { # tflint-ignore: azurerm_resources_missing_prevent_destroy
  name                            = local.host_storage_account_name
  resource_group_name             = data.azurerm_resource_group.lab.name
  location                        = data.azurerm_resource_group.lab.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  public_network_access           = "Enabled"
  default_to_oauth_authentication = true
  tags                            = local.tags
}

# Control-plane create. Shared keys stay off. AzureRM 5.10 uses the
# Resource Manager API, so the apply identity needs no blob data role
# to create the container.
# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_storage_container" "deployment" {
  name                  = local.deployment_container_name
  storage_account_id    = azurerm_storage_account.host.id
  container_access_type = "private"
}

#trivy:ignore:AVD-AZU-0012
resource "azurerm_storage_account" "page" { # tflint-ignore: azurerm_resources_missing_prevent_destroy
  name                            = local.page_storage_account_name
  resource_group_name             = data.azurerm_resource_group.lab.name
  location                        = data.azurerm_resource_group.lab.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  public_network_access           = "Enabled"
  default_to_oauth_authentication = true
  tags                            = local.tags
}

# Turns on the static website and creates $web. Contributor includes
# Microsoft.Storage/storageAccounts/blobServices/write. The first apply
# proves this with keys off.
resource "azurerm_storage_account_static_website" "page" {
  storage_account_id = azurerm_storage_account.page.id
  index_document     = "index.html"
  error_404_document = "index.html"
}
