# The nightly teardown identity (decision 16). It signs in only from
# the lab-teardown environment, which allows the main branch and has
# no reviewer. Vending gives it the role below on each lab group and
# access to that lab's state container. The first apply, from the
# laptop, creates the role. id-platform cannot edit it afterwards.

resource "azurerm_user_assigned_identity" "teardown" {
  name                = "id-teardown"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "teardown" {
  name                      = "github-lab-teardown"
  user_assigned_identity_id = azurerm_user_assigned_identity.teardown.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = local.teardown_subject
}

# Read and delete. It cannot delete the lab group, change access, or
# remove the vended identities and budget. Writes are added only if a
# destroy test shows they are needed.
resource "azurerm_role_definition" "teardown" {
  name        = "Lab Teardown (${var.name_suffix})"
  scope       = data.azurerm_subscription.current.id
  description = "Remove what a lab deployed. Assigned on lab resource groups only."

  permissions {
    actions = ["*/read", "*/delete"]
    not_actions = [
      "Microsoft.Resources/subscriptions/resourceGroups/delete",
      "Microsoft.Authorization/*/delete",
      "Microsoft.Authorization/*/write",
      "Microsoft.ManagedIdentity/*/delete",
      "Microsoft.Consumption/budgets/delete",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.current.id]
}
