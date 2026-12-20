# State for the labs root (decision 50).
# Applied by hand with this root. Blob access added here is on this container only.

resource "azurerm_storage_container" "labs" {
  name                  = var.labs_state_container_name
  storage_account_id    = data.azurerm_storage_account.state.id
  container_access_type = "private"

  # Holds Terraform state. Remove this only to delete it on purpose.
  lifecycle {
    prevent_destroy = true
  }
}

locals {
  # Same scope shape as the management state container: the account id
  # plus the blob container path. Not the whole account.
  labs_state_scope = "${data.azurerm_storage_account.state.id}/blobServices/default/containers/${azurerm_storage_container.labs.name}"
}

resource "azurerm_role_assignment" "labs_state" {
  scope                            = local.labs_state_scope
  role_definition_name             = "Storage Blob Data Contributor"
  principal_id                     = azurerm_user_assigned_identity.labs.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Read and write the labs root state blobs."
}

resource "azurerm_role_assignment" "platform_plan_labs_state" {
  scope                            = local.labs_state_scope
  role_definition_name             = "Storage Blob Data Reader"
  principal_id                     = azurerm_user_assigned_identity.platform_plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the plan job on main read labs state. It plans with -lock=false."
}
