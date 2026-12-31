# One module call per lab in the list. The list starts empty.

locals {
  repository_owner                 = split("/", var.github_repository)[0]
  repository_name                  = split("/", var.github_repository)[1]
  github_repository_subject_prefix = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}"
}

module "lab" {
  source   = "../../modules/lab"
  for_each = var.labs

  name                                 = each.key
  expires_on                           = each.value.expires_on
  subscription_roles                   = each.value.subscription_roles
  workspace_roles                      = each.value.workspace_roles
  group_roles                          = each.value.group_roles
  location                             = var.location
  name_suffix                          = var.name_suffix
  owner                                = var.owner
  project                              = var.project
  subscription_id                      = data.azurerm_subscription.current.subscription_id
  github_repository_subject_prefix     = local.github_repository_subject_prefix
  lab_state_storage_account_id         = data.azurerm_storage_account.lab_state.id
  teardown_principal_id                = data.azurerm_user_assigned_identity.teardown.principal_id
  teardown_role_definition_id          = data.azurerm_role_definition.teardown.role_definition_resource_id
  callback_url_access                  = each.value.callback_url_access
  callback_url_role_definition_id      = data.azurerm_role_definition.callback_url.role_definition_resource_id
  app_settings_read                    = each.value.app_settings_read
  app_settings_read_role_definition_id = data.azurerm_role_definition.app_settings_read.role_definition_resource_id
  platform_links                       = each.value.platform_links
  platform_links_role_definition_id    = data.azurerm_role_definition.platform_links.role_definition_resource_id
  sql_admin                            = each.value.sql_admin
  network_teardown                     = each.value.network_teardown
  network_teardown_role_definition_id  = data.azurerm_role_definition.network_teardown.role_definition_resource_id
  copies_group                         = each.value.copies_group
}
