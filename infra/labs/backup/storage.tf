# Public endpoint, Microsoft Entra ID sign-in only. Shared keys off.
# Geo-redundant storage (GRS) keeps a copy in the paired region.
# Versioning and soft delete keep earlier copies for 30 days.

# Accepted risk (decision 62, 25 Dec 2026): no network rules, so the network
# default is Allow. Callers are a laptop and later the networking stage, and
# their addresses change. Access still needs Microsoft Entra sign-in and an
# Azure role: shared keys are off, public blob access is off, TLS 1.2 minimum.
# Made-up data only. Review when the networking stage starts. Scoped to this
# one resource, not the whole repo.
#trivy:ignore:AVD-AZU-0012
# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_storage_account" "files" {
  name                            = local.storage_account_name
  resource_group_name             = data.azurerm_resource_group.lab.name
  location                        = data.azurerm_resource_group.lab.location
  account_tier                    = "Standard"
  account_replication_type        = "GRS"
  account_kind                    = "StorageV2"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  public_network_access           = "Enabled"
  default_to_oauth_authentication = true
  tags                            = local.tags

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 30
    }

    container_delete_retention_policy {
      days = 30
    }
  }
}

# Control-plane create. Shared keys stay off. The apply identity needs
# no blob data role: AzureRM 5.10 uses the Resource Manager API.
# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_storage_container" "files" {
  name                  = local.container_name
  storage_account_id    = azurerm_storage_account.files.id
  container_access_type = "private"
}

# Current files: cool at 30 days, archive at 90, delete at 365.
# Old versions: delete at 365, counted from when the version was written.
resource "azurerm_storage_management_policy" "files" {
  storage_account_id = azurerm_storage_account.files.id

  rule {
    name    = "retain-then-tier"
    enabled = true

    filters {
      prefix_match = [
        "${local.container_name}/documents/",
        "${local.container_name}/database-exports/",
        "${local.container_name}/application-files/",
      ]
      blob_types = ["blockBlob"]
    }

    actions {
      base_blob {
        tier_to_cool_after_days_since_modification_greater_than    = 30
        tier_to_archive_after_days_since_modification_greater_than = 90
        delete_after_days_since_modification_greater_than          = 365
      }

      version {
        delete_after_days_since_creation = 365
      }
    }
  }
}
