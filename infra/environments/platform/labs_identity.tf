# id-labs applies the labs root (decisions 51 and 54). It signs in only
# from the labs-apply environment, which waits for approval. Applied by
# hand with this root. Its grant condition is the id-platform list plus
# the callback URL role, the platform links role, the app settings
# read role, the network teardown role, and the three disk backup roles.

resource "azurerm_user_assigned_identity" "labs" {
  name                = "id-labs"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "labs_apply" {
  name                      = "github-labs-apply"
  user_assigned_identity_id = azurerm_user_assigned_identity.labs.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.labs_subject
}

# Vending writes: resource groups and user-assigned identities.
# */read covers reads. No policy, Key Vault, storage account, or
# Microsoft.Authorization actions.
resource "azurerm_role_definition" "labs_vending" {
  name        = "Labs Vending (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "Vend a lab resource group and its user-assigned identities. No policy, secrets, or role writes."

  permissions {
    actions = [
      "*/read",
      "Microsoft.Resources/subscriptions/resourceGroups/read",
      "Microsoft.Resources/subscriptions/resourceGroups/write",
      "Microsoft.Resources/subscriptions/resourceGroups/delete",
      "Microsoft.ManagedIdentity/userAssignedIdentities/read",
      "Microsoft.ManagedIdentity/userAssignedIdentities/write",
      "Microsoft.ManagedIdentity/userAssignedIdentities/delete",
      "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/read",
      "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/write",
      "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/delete",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}

resource "azurerm_role_assignment" "labs_vending" {
  scope                            = data.azurerm_subscription.current.id
  role_definition_id               = azurerm_role_definition.labs_vending.role_definition_resource_id
  principal_id                     = azurerm_user_assigned_identity.labs.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Labs pipeline. Custom role labs-vending. No policy or role writes."
}

# Control plane only: create and delete a lab's state container.
# Assigned on the lab state account, never on the main state account.
resource "azurerm_role_definition" "labs_vending_state" {
  name        = "Labs Vending State (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "Read, write, and delete blob containers. Assigned on the lab state account only."

  permissions {
    actions = [
      "Microsoft.Storage/storageAccounts/blobServices/containers/read",
      "Microsoft.Storage/storageAccounts/blobServices/containers/write",
      "Microsoft.Storage/storageAccounts/blobServices/containers/delete",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}

resource "azurerm_role_assignment" "labs_vending_state" {
  scope                            = azurerm_storage_account.lab_state.id
  role_definition_id               = azurerm_role_definition.labs_vending_state.role_definition_resource_id
  principal_id                     = azurerm_user_assigned_identity.labs.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Create and delete lab state containers on the lab state account only."
}

resource "azurerm_role_assignment" "labs_role_admin" {
  scope                            = data.azurerm_subscription.current.id
  role_definition_name             = "Role Based Access Control Administrator"
  principal_id                     = azurerm_user_assigned_identity.labs.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  condition_version                = "2.0"
  condition                        = local.labs_grant_condition
  description                      = "May grant only the allow-list, and only to app identities. Owner is not on the list."
}

# One action: read a Logic App trigger callback URL. Assigned on a lab
# group only, and only when that lab sets callback_url_access.
resource "azurerm_role_definition" "callback_url" {
  name        = "Lab Callback URL (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "Read a Logic App trigger callback URL. Assigned on a lab resource group only."

  permissions {
    actions = [
      "Microsoft.Logic/workflows/triggers/listCallbackUrl/action",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}

# One action: list function app settings. Assigned on a lab group
# only, and only when that lab sets app_settings_read. Reader cannot
# list those settings. This role cannot deploy code.
resource "azurerm_role_definition" "app_settings_read" {
  name        = "Lab App Settings Read (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "List function app settings. Assigned on a lab resource group only."

  permissions {
    actions = [
      "Microsoft.Web/sites/config/list/action",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}

# Two actions: read the platform action group, and join the Outlook
# connection. Assigned on those two items only, and only when a lab
# sets platform_links.
resource "azurerm_role_definition" "platform_links" {
  name        = "Lab Platform Links (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "Read the platform action group and join the Outlook connection. Assigned on those two items only."

  permissions {
    actions = [
      "Microsoft.Insights/actionGroups/read",
      "Microsoft.Web/connections/join/action",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}

# Update a subnet, join a network security group and a route table, write
# a NAT gateway, and join a NAT gateway and a public IP. Destroy of the
# network lab needed the first three. The disk lab is assumed to need the
# last three to detach a NAT gateway; that has not been proven by a failed
# destroy. Assigned on a lab group only when that lab sets
# network_teardown. Lab Teardown stays read and delete. The 31 December
# destroy detached the store subnet, which held only a network security
# group, then failed on both spoke subnets, which still held a network
# security group and a route table. Microsoft lists join/action as the
# permission to join those two resources, so those two actions were added
# after that destroy asked for them. Zeon picked option A on 31 December:
# add the three disk actions to this same role rather than a delete-only
# teardown.
resource "azurerm_role_definition" "network_teardown" {
  name        = "Lab Network Teardown (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "Detach subnet associations, and write or join a NAT gateway and join a public IP. Assigned on a lab resource group only when that lab sets network_teardown."

  permissions {
    actions = [
      "Microsoft.Network/virtualNetworks/subnets/write",
      "Microsoft.Network/networkSecurityGroups/join/action",
      "Microsoft.Network/routeTables/join/action",
      "Microsoft.Network/natGateways/write",
      "Microsoft.Network/natGateways/join/action",
      "Microsoft.Network/publicIPAddresses/join/action",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}
