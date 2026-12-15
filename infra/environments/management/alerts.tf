# Email action group and four activity-log alerts: role assignment
# writes, policy assignment writes, policy assignment deletes, and
# lock deletes. short_name allows 12 characters. agzeon01 is 8.
# The address comes from alert_email.
# Role assignment deletes are left out on purpose: every lab teardown
# deletes role assignments, so that alert would email each time.
# Revisit once lab teardown is automated.

resource "azurerm_monitor_action_group" "platform" {
  name                = "ag-platform-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.platform.name
  short_name          = "ag${var.name_suffix}"

  email_receiver {
    name                    = "alert-email"
    email_address           = var.alert_email
    use_common_alert_schema = true
  }

  tags = local.tags
}

resource "azurerm_monitor_activity_log_alert" "role_assignments" {
  name                = "alert-role-write-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.platform.name
  location            = "global"
  scopes              = [data.azurerm_subscription.current.id]
  description         = "A role assignment was created or updated."
  enabled             = true

  criteria {
    category       = "Administrative"
    operation_name = "Microsoft.Authorization/roleAssignments/write"
    status         = "Succeeded"
  }

  action {
    action_group_id = azurerm_monitor_action_group.platform.id
  }

  tags = local.tags
}

resource "azurerm_monitor_activity_log_alert" "policy_assignments" {
  name                = "alert-policy-write-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.platform.name
  location            = "global"
  scopes              = [data.azurerm_subscription.current.id]
  description         = "A policy assignment was created or updated."
  enabled             = true

  criteria {
    category       = "Administrative"
    operation_name = "Microsoft.Authorization/policyAssignments/write"
    status         = "Succeeded"
  }

  action {
    action_group_id = azurerm_monitor_action_group.platform.id
  }

  tags = local.tags
}

resource "azurerm_monitor_activity_log_alert" "policy_assignment_deletes" {
  name                = "alert-policy-delete-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.platform.name
  location            = "global"
  scopes              = [data.azurerm_subscription.current.id]
  description         = "A policy assignment was deleted."
  enabled             = true

  criteria {
    category       = "Administrative"
    operation_name = "Microsoft.Authorization/policyAssignments/delete"
    status         = "Succeeded"
  }

  action {
    action_group_id = azurerm_monitor_action_group.platform.id
  }

  tags = local.tags
}

resource "azurerm_monitor_activity_log_alert" "lock_deletes" {
  name                = "alert-lock-delete-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.platform.name
  location            = "global"
  scopes              = [data.azurerm_subscription.current.id]
  description         = "A resource lock was deleted."
  enabled             = true

  criteria {
    category       = "Administrative"
    operation_name = "Microsoft.Authorization/locks/delete"
    status         = "Succeeded"
  }

  action {
    action_group_id = azurerm_monitor_action_group.platform.id
  }

  tags = local.tags
}
