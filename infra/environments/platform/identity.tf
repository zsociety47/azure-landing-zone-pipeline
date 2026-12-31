# id-platform writes. It signs in only from the platform-apply
# environment, which waits for approval. id-platform-plan is what
# the plan job on main uses, and it can only read. Pull requests
# have no Azure sign-in. No app registration and
# no stored password. A break-glass Owner stays outside Terraform.
# Nothing here grants Owner or User Access Administrator.

data "azurerm_role_definition" "grantable" {
  for_each = local.grantable_role_names
  name     = each.value
  scope    = data.azurerm_subscription.current.id
}

data "azurerm_role_definition" "labs_grantable" {
  for_each = local.labs_only_grantable_role_names
  name     = each.value
  scope    = data.azurerm_subscription.current.id
}

locals {
  grantable_role_guids = concat(
    [for role in data.azurerm_role_definition.grantable : basename(role.role_definition_id)],
    [basename(azurerm_role_definition.teardown.role_definition_resource_id)],
  )
  grant_condition = <<-EOT
(
 (
  !(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})
 )
 OR
 (
  @Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${join(", ", local.grantable_role_guids)}}
  AND
  @Request[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'}
 )
)
AND
(
 (
  !(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'})
 )
 OR
 (
  @Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${join(", ", local.grantable_role_guids)}}
  AND
  @Resource[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'}
 )
)
EOT
  # id-labs may also grant the callback URL role, the platform links role,
  # the app settings read role, the network teardown role, and the three
  # disk backup roles. id-platform may not.
  labs_grantable_role_guids = concat(
    local.grantable_role_guids,
    [basename(azurerm_role_definition.callback_url.role_definition_resource_id)],
    [basename(azurerm_role_definition.platform_links.role_definition_resource_id)],
    [basename(azurerm_role_definition.app_settings_read.role_definition_resource_id)],
    [basename(azurerm_role_definition.network_teardown.role_definition_resource_id)],
    [for role in data.azurerm_role_definition.labs_grantable : basename(role.role_definition_id)],
  )
  labs_grant_condition = <<-EOT
(
 (
  !(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})
 )
 OR
 (
  @Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${join(", ", local.labs_grantable_role_guids)}}
  AND
  @Request[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'}
 )
)
AND
(
 (
  !(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'})
 )
 OR
 (
  @Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${join(", ", local.labs_grantable_role_guids)}}
  AND
  @Resource[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'}
 )
)
EOT
}

resource "azurerm_user_assigned_identity" "platform" {
  name                = "id-platform"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.tags
}

resource "azurerm_user_assigned_identity" "platform_plan" {
  name                = "id-platform-plan"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "plan" {
  name                      = "github-main-plan"
  user_assigned_identity_id = azurerm_user_assigned_identity.platform_plan.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.plan_subject
}

resource "azurerm_federated_identity_credential" "apply" {
  name                      = "github-platform-apply"
  user_assigned_identity_id = azurerm_user_assigned_identity.platform.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.apply_subject
}

resource "azurerm_role_assignment" "platform_contributor" {
  scope                            = data.azurerm_subscription.current.id
  role_definition_name             = "Contributor"
  principal_id                     = azurerm_user_assigned_identity.platform.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Platform pipeline. Contributor cannot write policy assignments."
}

resource "azurerm_role_assignment" "platform_policy" {
  scope                            = data.azurerm_subscription.current.id
  role_definition_name             = "Resource Policy Contributor"
  principal_id                     = azurerm_user_assigned_identity.platform.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the platform pipeline assign policy. Contributor cannot."
}

resource "azurerm_role_assignment" "platform_state" {
  scope                            = data.azurerm_storage_container.state.id
  role_definition_name             = "Storage Blob Data Contributor"
  principal_id                     = azurerm_user_assigned_identity.platform.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Read and write the state blobs in the shared container."
}

resource "azurerm_role_assignment" "platform_role_admin" {
  scope                            = data.azurerm_subscription.current.id
  role_definition_name             = "Role Based Access Control Administrator"
  principal_id                     = azurerm_user_assigned_identity.platform.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  condition_version                = "2.0"
  condition                        = local.grant_condition
  description                      = "May grant only the allow-list, and only to app identities. Owner is not on the list."
}

# Plan only, so this identity must not be able to write. Only
# code already merged to main can sign in as it.
resource "azurerm_role_assignment" "platform_plan_reader" {
  scope                            = data.azurerm_subscription.current.id
  role_definition_name             = "Reader"
  principal_id                     = azurerm_user_assigned_identity.platform_plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
}

resource "azurerm_role_assignment" "platform_plan_state" {
  scope                            = data.azurerm_storage_container.state.id
  role_definition_name             = "Storage Blob Data Reader"
  principal_id                     = azurerm_user_assigned_identity.platform_plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the plan job on main read state. It plans with -lock=false."
}
