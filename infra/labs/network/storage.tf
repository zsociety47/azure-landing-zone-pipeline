# Records store: public access off, shared keys off. In proof 3 the
# machine reaches it through the private endpoint and reads no files.
# Flow log store: shared keys on, logs only. A company would turn shared keys off and give Network Watcher
# a managed identity. This proof keeps keys on so Network Watcher can
# write. No managed identity. No AzAPI.

#trivy:ignore:AVD-AZU-0012
resource "azurerm_storage_account" "records" { # tflint-ignore: azurerm_resources_missing_prevent_destroy
  name                            = local.records_storage_account_name
  resource_group_name             = data.azurerm_resource_group.lab.name
  location                        = data.azurerm_resource_group.lab.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  public_network_access           = "Disabled"
  default_to_oauth_authentication = true
  tags                            = local.tags
}

# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_storage_container" "records" {
  name                  = local.records_container_name
  storage_account_id    = azurerm_storage_account.records.id
  container_access_type = "private"
}

resource "azurerm_private_dns_zone" "blob" {
  name                = local.blob_dns_zone_name
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "records" {
  name                 = "link-records"
  private_dns_zone_id  = azurerm_private_dns_zone.blob.id
  virtual_network_id   = azurerm_virtual_network.records.id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "hub" {
  name                 = "link-hub"
  private_dns_zone_id  = azurerm_private_dns_zone.blob.id
  virtual_network_id   = azurerm_virtual_network.hub.id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_private_endpoint" "records_store" {
  name                = "pep-records-store"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  subnet_id           = azurerm_subnet.records_store.id
  tags                = local.tags

  private_service_connection {
    name                           = "psc-records-store"
    private_connection_resource_id = azurerm_storage_account.records.id
    is_manual_connection           = false
    subresource_names              = ["blob"]
  }

  private_dns_zone_group {
    name                 = "blob"
    private_dns_zone_ids = [azurerm_private_dns_zone.blob.id]
  }
}

# Network Watcher writes flow logs with a shared access signature, so
# this account keeps shared keys on. Public network access stays on
# because the writer is outside the virtual networks.
#trivy:ignore:AVD-AZU-0012
resource "azurerm_storage_account" "flow" { # tflint-ignore: azurerm_resources_missing_prevent_destroy
  name                            = local.flow_storage_account_name
  resource_group_name             = data.azurerm_resource_group.lab.name
  location                        = data.azurerm_resource_group.lab.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = true
  public_network_access           = "Enabled"
  tags                            = local.tags
}
