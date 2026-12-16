# Subscription policies (stage 3). Every assignment sets its effect.
# The three built-in effects are Audit, including allowed locations,
# whose built-in default is Deny. The tag rule reads
# var.tag_policy_effect so a later pull request can set Deny in one line.
# Enforcement stays on, so that later Deny value is what Azure applies.
# not_scopes on the built-ins are the platform, tfstate and lab state
# groups. Storage public access also excludes the static website
# account, not that account's group. The tag rule excludes those three
# groups and the static website group by name inside the rule, so its
# not_scopes stay empty.
# In the tag rule, exists is the string "false". The policy language
# does not take a boolean there.

locals {
  excluded_group_names = [
    var.resource_group_name,
    "rg-tfstate-${var.name_suffix}",
    "rg-labstate-${var.name_suffix}",
  ]
  static_web_group_name   = "rg-staticweb-poc-${var.name_suffix}"
  static_web_account_name = "ststaticwebpoc${var.name_suffix}"
  tag_excluded_names      = concat(local.excluded_group_names, [local.static_web_group_name])
  group_id_prefix         = "${data.azurerm_subscription.current.id}/resourceGroups"
  excluded_group_ids      = [for name in local.excluded_group_names : "${local.group_id_prefix}/${name}"]
  # Built from names. The storage account data source would read the
  # account's access keys into state, and nothing here needs them.
  static_web_account_id = "${local.group_id_prefix}/${local.static_web_group_name}/providers/Microsoft.Storage/storageAccounts/${local.static_web_account_name}"
}

# Built-in "Allowed locations".
data "azurerm_policy_definition" "allowed_locations" {
  name = "e56962a6-4747-49cd-b67b-bf8b01975c4c"
}

# Built-in "Storage accounts should disable public network access".
data "azurerm_policy_definition" "storage_public" {
  name = "b2982f36-99f2-4db5-8eff-283140c09693"
}

# Built-in "Azure Key Vault should disable public network access".
data "azurerm_policy_definition" "key_vault_public" {
  name = "405c5871-3e91-4644-8a63-58e19d68ff5b"
}

resource "azurerm_subscription_policy_assignment" "locations" {
  name                 = "audit-locations-${var.name_suffix}"
  display_name         = "Allowed locations"
  description          = "Audit only. Resources outside East US are non-compliant."
  subscription_id      = data.azurerm_subscription.current.id
  policy_definition_id = data.azurerm_policy_definition.allowed_locations.id
  not_scopes           = local.excluded_group_ids
  parameters = jsonencode({
    listOfAllowedLocations = {
      value = ["eastus"]
    }
    effect = {
      value = "Audit"
    }
  })
}

resource "azurerm_subscription_policy_assignment" "storage_public" {
  name                 = "audit-storage-public-${var.name_suffix}"
  display_name         = "Storage accounts should disable public network access"
  description          = "Audit only. The static website account is the one extra exclusion."
  subscription_id      = data.azurerm_subscription.current.id
  policy_definition_id = data.azurerm_policy_definition.storage_public.id
  not_scopes           = concat(local.excluded_group_ids, [local.static_web_account_id])
  parameters = jsonencode({
    effect = {
      value = "Audit"
    }
  })
}

resource "azurerm_subscription_policy_assignment" "key_vault_public" {
  name                 = "audit-keyvault-public-${var.name_suffix}"
  display_name         = "Azure Key Vault should disable public network access"
  description          = "Audit only."
  subscription_id      = data.azurerm_subscription.current.id
  policy_definition_id = data.azurerm_policy_definition.key_vault_public.id
  not_scopes           = local.excluded_group_ids
  parameters = jsonencode({
    effect = {
      value = "Audit"
    }
  })
}

resource "azurerm_policy_definition" "lab_tags" {
  name         = "lab-tags-${var.name_suffix}"
  policy_type  = "Custom"
  mode         = "All"
  display_name = "Lab resource groups require owner, project and expires-on"
  description  = "Lab groups named rg-*-${var.name_suffix} are non-compliant when owner, project or expires-on is missing."
  policy_rule = jsonencode({
    if = {
      allOf = [
        {
          field  = "type"
          equals = "Microsoft.Resources/subscriptions/resourceGroups"
        },
        {
          field = "name"
          like  = "rg-*-${var.name_suffix}"
        },
        {
          field = "name"
          notIn = local.tag_excluded_names
        },
        {
          anyOf = [
            {
              field  = "tags['owner']"
              exists = "false"
            },
            {
              field  = "tags['project']"
              exists = "false"
            },
            {
              field  = "tags['expires-on']"
              exists = "false"
            },
          ]
        },
      ]
    }
    then = {
      effect = "[parameters('effect')]"
    }
  })
  parameters = jsonencode({
    effect = {
      type          = "String"
      allowedValues = ["Audit", "Deny", "Disabled"]
      defaultValue  = "Audit"
      metadata = {
        displayName = "Effect"
        description = "Audit, Deny, or Disabled."
      }
    }
  })
}

resource "azurerm_subscription_policy_assignment" "lab_tags" {
  name                 = "audit-lab-tags-${var.name_suffix}"
  display_name         = "Lab resource groups require owner, project and expires-on"
  description          = "Effect comes from tag_policy_effect. Audit until the flip pull request."
  subscription_id      = data.azurerm_subscription.current.id
  policy_definition_id = azurerm_policy_definition.lab_tags.id
  not_scopes           = []
  parameters = jsonencode({
    effect = {
      value = var.tag_policy_effect
    }
  })
}
