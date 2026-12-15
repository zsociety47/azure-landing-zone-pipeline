# Lab state has its own home (decision 14). Not locked, so a lab's
# role assignments can be removed. One container per lab, created by
# vending. No expires-on and no lifetime tag, so the sweep skips it.

resource "azurerm_resource_group" "lab_state" {
  name     = var.lab_state_resource_group_name
  location = var.location
  tags     = local.tags
}

# Accepted risk (decision 39, 15 Dec 2026): no network rules, so the network
# default is Allow. Callers are GitHub-hosted runners and a laptop, and their
# addresses change, so an address allow-list would break lab runs. Access still
# needs Microsoft Entra sign-in and an Azure role: shared keys are off, public
# blob access is off, TLS 1.2 minimum, no local users. Review when the
# networking stage starts. Scoped to this one resource, not the whole repo.
#trivy:ignore:AVD-AZU-0012
resource "azurerm_storage_account" "lab_state" {
  name                     = var.lab_state_storage_account_name
  resource_group_name      = azurerm_resource_group.lab_state.name
  location                 = azurerm_resource_group.lab_state.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  account_kind             = "StorageV2"

  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  default_to_oauth_authentication = true
  local_user_enabled              = false

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 7
    }

    container_delete_retention_policy {
      days = 7
    }
  }

  tags = local.tags

  # Holds Terraform state. Remove this only to delete it on purpose.
  lifecycle {
    prevent_destroy = true
  }
}
