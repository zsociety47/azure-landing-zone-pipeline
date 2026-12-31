# One lab: a tagged group, three identities, one state container, and
# the role assignments those identities need. A lab that sets sql_admin
# also gets id-sqladmin-<name>, with GitHub sign-in and no Azure roles.
# No policy, network, budget, or Key Vault.

locals {
  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = var.expires_on
  }

  plan_subject  = "${var.github_repository_subject_prefix}:environment:lab-plan-${var.name}"
  apply_subject = "${var.github_repository_subject_prefix}:environment:lab-apply-${var.name}"

  platform_resource_group_name = "rg-platform-${var.name_suffix}"
  platform_action_group_id     = "/subscriptions/${var.subscription_id}/resourceGroups/${local.platform_resource_group_name}/providers/microsoft.insights/actionGroups/ag-platform-${var.name_suffix}"
  outlook_connection_id        = "/subscriptions/${var.subscription_id}/resourceGroups/${local.platform_resource_group_name}/providers/Microsoft.Web/connections/outlook-platform-${var.name_suffix}"
  platform_workspace_id        = "/subscriptions/${var.subscription_id}/resourceGroups/${local.platform_resource_group_name}/providers/Microsoft.OperationalInsights/workspaces/log-platform-${var.name_suffix}"
}

resource "azurerm_resource_group" "lab" {
  name     = "rg-${var.name}-${var.name_suffix}"
  location = var.location
  tags     = local.tags
}

# Disk copies live apart from the test disk. Only the disk lab sets this.
resource "azurerm_resource_group" "copies" {
  count = var.copies_group ? 1 : 0

  name     = "rg-${var.name}copies-${var.name_suffix}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_user_assigned_identity" "plan" {
  name                = "id-plan-${var.name}"
  location            = azurerm_resource_group.lab.location
  resource_group_name = azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_user_assigned_identity" "workload" {
  name                = "id-workload-${var.name}"
  location            = azurerm_resource_group.lab.location
  resource_group_name = azurerm_resource_group.lab.name
  tags                = local.tags
}

# The identity the lab app runs as. It has no GitHub sign-in.
resource "azurerm_user_assigned_identity" "uami" {
  name                = "uami-${var.name}"
  location            = azurerm_resource_group.lab.location
  resource_group_name = azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "plan" {
  name                      = "github-lab-plan"
  user_assigned_identity_id = azurerm_user_assigned_identity.plan.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.plan_subject
}

resource "azurerm_federated_identity_credential" "workload" {
  name                      = "github-lab-apply"
  user_assigned_identity_id = azurerm_user_assigned_identity.workload.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.apply_subject
}

# Database admin identity. Same apply subject as id-workload. No roles.
resource "azurerm_user_assigned_identity" "sql_admin" {
  count = var.sql_admin ? 1 : 0

  name                = "id-sqladmin-${var.name}"
  location            = azurerm_resource_group.lab.location
  resource_group_name = azurerm_resource_group.lab.name
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "sql_admin" {
  count = var.sql_admin ? 1 : 0

  name                      = "github-lab-sqladmin"
  user_assigned_identity_id = azurerm_user_assigned_identity.sql_admin[0].id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.apply_subject
}

# Decision 14 and 17: one container per lab, and it stays deletable.
# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_storage_container" "lab" {
  name                  = "lab-${var.name}"
  storage_account_id    = var.lab_state_storage_account_id
  container_access_type = "private"
}

resource "azurerm_role_assignment" "plan_reader" {
  scope                            = azurerm_resource_group.lab.id
  role_definition_name             = "Reader"
  principal_id                     = azurerm_user_assigned_identity.plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab plan identity read this lab group."
}

resource "azurerm_role_assignment" "plan_copies_reader" {
  count = var.copies_group ? 1 : 0

  scope                            = azurerm_resource_group.copies[0].id
  role_definition_name             = "Reader"
  principal_id                     = azurerm_user_assigned_identity.plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab plan identity read the disk copies group."
}

resource "azurerm_role_assignment" "plan_state" {
  scope                            = azurerm_storage_container.lab.id
  role_definition_name             = "Storage Blob Data Reader"
  principal_id                     = azurerm_user_assigned_identity.plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab plan identity read this lab's state container only."
}

resource "azurerm_role_assignment" "workload_contributor" {
  scope                            = azurerm_resource_group.lab.id
  role_definition_name             = "Contributor"
  principal_id                     = azurerm_user_assigned_identity.workload.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab apply identity write this lab group."
}

resource "azurerm_role_assignment" "workload_state" {
  scope                            = azurerm_storage_container.lab.id
  role_definition_name             = "Storage Blob Data Contributor"
  principal_id                     = azurerm_user_assigned_identity.workload.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab apply identity write this lab's state container only."
}

resource "azurerm_role_assignment" "uami_subscription" {
  for_each = var.subscription_roles

  scope                            = "/subscriptions/${var.subscription_id}"
  role_definition_name             = each.value
  principal_id                     = azurerm_user_assigned_identity.uami.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Allow-listed subscription role for the lab runtime identity."
}

# Decision 57: a lab that lists workspace roles gets them on
# log-platform-<suffix> only. The workspace id is built from names.
resource "azurerm_role_assignment" "uami_workspace" {
  for_each = var.workspace_roles

  scope                            = local.platform_workspace_id
  role_definition_name             = each.value
  principal_id                     = azurerm_user_assigned_identity.uami.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Allow-listed workspace role for the lab runtime identity."
}

# A lab that lists group roles gets them on rg-<name>-<suffix> only.
resource "azurerm_role_assignment" "uami_group" {
  for_each = var.group_roles

  scope                            = azurerm_resource_group.lab.id
  role_definition_name             = each.value
  principal_id                     = azurerm_user_assigned_identity.uami.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Allow-listed group role for the lab runtime identity."
}

resource "azurerm_role_assignment" "teardown_group" {
  scope                            = azurerm_resource_group.lab.id
  role_definition_id               = var.teardown_role_definition_id
  principal_id                     = var.teardown_principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lab Teardown role on this lab group only."
}

resource "azurerm_role_assignment" "teardown_copies" {
  count = var.copies_group ? 1 : 0

  scope                            = azurerm_resource_group.copies[0].id
  role_definition_id               = var.teardown_role_definition_id
  principal_id                     = var.teardown_principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lab Teardown role on the disk copies group only."
}

# Only a lab that sets the flag gets this one-action role. Destroy
# detaches network security groups and route tables by writing the subnet.
resource "azurerm_role_assignment" "teardown_network" {
  count = var.network_teardown ? 1 : 0

  scope                            = azurerm_resource_group.lab.id
  role_definition_id               = var.network_teardown_role_definition_id
  principal_id                     = var.teardown_principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets teardown detach subnet associations in this lab group."
}

# Decision 15: only a lab that sets the flag gets this one-action role.
resource "azurerm_role_assignment" "plan_callback_url" {
  count = var.callback_url_access ? 1 : 0

  scope                            = azurerm_resource_group.lab.id
  role_definition_id               = var.callback_url_role_definition_id
  principal_id                     = azurerm_user_assigned_identity.plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab plan identity read this lab's Logic App callback URL."
}

resource "azurerm_role_assignment" "teardown_callback_url" {
  count = var.callback_url_access ? 1 : 0

  scope                            = azurerm_resource_group.lab.id
  role_definition_id               = var.callback_url_role_definition_id
  principal_id                     = var.teardown_principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets teardown read this lab's Logic App callback URL."
}

# Only a lab that sets the flag gets this one-action role.
# Reader cannot list function app settings. The Lab Teardown role
# is not widened.
resource "azurerm_role_assignment" "plan_app_settings_read" {
  count = var.app_settings_read ? 1 : 0

  scope                            = azurerm_resource_group.lab.id
  role_definition_id               = var.app_settings_read_role_definition_id
  principal_id                     = azurerm_user_assigned_identity.plan.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab plan identity list this lab's function app settings."
}

resource "azurerm_role_assignment" "teardown_app_settings_read" {
  count = var.app_settings_read ? 1 : 0

  scope                            = azurerm_resource_group.lab.id
  role_definition_id               = var.app_settings_read_role_definition_id
  principal_id                     = var.teardown_principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets teardown list this lab's function app settings."
}

# Decision 59: only a lab that sets the flag gets this two-action role,
# and only on the two platform items. Never on the group or subscription.
resource "azurerm_role_assignment" "workload_platform_action_group" {
  count = var.platform_links ? 1 : 0

  scope                            = local.platform_action_group_id
  role_definition_id               = var.platform_links_role_definition_id
  principal_id                     = azurerm_user_assigned_identity.workload.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab apply identity read the platform action group."
}

resource "azurerm_role_assignment" "workload_platform_connection" {
  count = var.platform_links ? 1 : 0

  scope                            = local.outlook_connection_id
  role_definition_id               = var.platform_links_role_definition_id
  principal_id                     = azurerm_user_assigned_identity.workload.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets the lab apply identity join the Outlook connection."
}

# Destroy has to write state, so teardown gets Contributor on this
# container. Decision 16 said read and delete; this write is the extra.
resource "azurerm_role_assignment" "teardown_state" {
  scope                            = azurerm_storage_container.lab.id
  role_definition_name             = "Storage Blob Data Contributor"
  principal_id                     = var.teardown_principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Lets teardown write this lab's state container during destroy."
}
