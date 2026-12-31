mock_provider "azurerm" {
  override_resource {
    target = azurerm_resource_group.lab
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01"
    }
    override_during = plan
  }

  override_resource {
    target = azurerm_user_assigned_identity.plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-plan-costdash"
    }
    override_during = plan
  }

  override_resource {
    target = azurerm_user_assigned_identity.workload
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-workload-costdash"
    }
    override_during = plan
  }

  override_resource {
    target = azurerm_user_assigned_identity.uami
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01/providers/Microsoft.ManagedIdentity/userAssignedIdentities/uami-costdash"
    }
    override_during = plan
  }

  override_resource {
    target = azurerm_user_assigned_identity.sql_admin[0]
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-sqladmin-costdash"
    }
    override_during = plan
  }
}

variables {
  name                                 = "costdash"
  expires_on                           = "2026-12-31"
  subscription_roles                   = ["Cost Management Reader", "Log Analytics Data Reader"]
  location                             = "East US"
  name_suffix                          = "zeon01"
  owner                                = "zeon"
  project                              = "azure-landing-zone-pipeline"
  subscription_id                      = "00000000-0000-0000-0000-000000000000"
  github_repository_subject_prefix     = "repo:example@1/example@2"
  lab_state_storage_account_id         = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-example/providers/Microsoft.Storage/storageAccounts/stexample"
  teardown_principal_id                = "00000000-0000-0000-0000-000000000001"
  teardown_role_definition_id          = "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/00000000-0000-0000-0000-000000000002"
  callback_url_role_definition_id      = "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/00000000-0000-0000-0000-000000000003"
  app_settings_read_role_definition_id = "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/00000000-0000-0000-0000-000000000005"
  platform_links_role_definition_id    = "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/00000000-0000-0000-0000-000000000004"
  network_teardown_role_definition_id  = "/subscriptions/00000000-0000-0000-0000-000000000000/providers/Microsoft.Authorization/roleDefinitions/00000000-0000-0000-0000-000000000006"
}

run "plans_one_lab" {
  command = plan

  assert {
    condition     = azurerm_resource_group.lab.name == "rg-costdash-zeon01"
    error_message = "Resource group name must be rg-<name>-<suffix>."
  }

  assert {
    condition = (
      azurerm_resource_group.lab.tags["owner"] == "zeon" &&
      azurerm_resource_group.lab.tags["project"] == "azure-landing-zone-pipeline" &&
      azurerm_resource_group.lab.tags["expires-on"] == "2026-12-31" &&
      length(azurerm_resource_group.lab.tags) == 3
    )
    error_message = "Resource group must have owner, project, and expires-on tags."
  }

  assert {
    condition     = azurerm_federated_identity_credential.plan.subject == "repo:example@1/example@2:environment:lab-plan-costdash"
    error_message = "Plan identity subject must use lab-plan-<name>."
  }

  assert {
    condition     = azurerm_federated_identity_credential.workload.subject == "repo:example@1/example@2:environment:lab-apply-costdash"
    error_message = "Apply identity subject must use lab-apply-<name>."
  }

  assert {
    condition     = azurerm_user_assigned_identity.uami.name == "uami-costdash"
    error_message = "Runtime identity must be uami-<name>."
  }

  assert {
    condition = (
      azurerm_user_assigned_identity.plan.name == "id-plan-costdash" &&
      azurerm_user_assigned_identity.workload.name == "id-workload-costdash"
    )
    error_message = "Plan and apply identities must use the lab name."
  }

  assert {
    condition = (
      azurerm_federated_identity_credential.plan.user_assigned_identity_id == azurerm_user_assigned_identity.plan.id &&
      azurerm_federated_identity_credential.workload.user_assigned_identity_id == azurerm_user_assigned_identity.workload.id &&
      azurerm_federated_identity_credential.plan.user_assigned_identity_id != azurerm_user_assigned_identity.uami.id &&
      azurerm_federated_identity_credential.workload.user_assigned_identity_id != azurerm_user_assigned_identity.uami.id
    )
    error_message = "Federated credentials belong to the plan and apply identities. The runtime identity has none."
  }

  assert {
    condition     = azurerm_storage_container.lab.name == "lab-costdash"
    error_message = "State container must be lab-<name>."
  }

  assert {
    condition     = azurerm_role_assignment.teardown_group.role_definition_id == var.teardown_role_definition_id
    error_message = "id-teardown must get the Lab Teardown role on the lab group."
  }

  assert {
    condition     = azurerm_role_assignment.teardown_state.role_definition_name == "Storage Blob Data Contributor"
    error_message = "id-teardown must get Storage Blob Data Contributor on the lab container."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.plan_callback_url) == 0 &&
      length(azurerm_role_assignment.teardown_callback_url) == 0
    )
    error_message = "The callback URL role must stay off unless callback_url_access is true."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.plan_app_settings_read) == 0 &&
      length(azurerm_role_assignment.teardown_app_settings_read) == 0
    )
    error_message = "The app settings read role must stay off unless app_settings_read is true."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.workload_platform_action_group) == 0 &&
      length(azurerm_role_assignment.workload_platform_connection) == 0
    )
    error_message = "The platform links role must stay off unless platform_links is true."
  }

  assert {
    condition     = length(azurerm_role_assignment.teardown_network) == 0
    error_message = "The network teardown role must stay off unless network_teardown is true."
  }

  assert {
    condition = (
      length(azurerm_resource_group.copies) == 0 &&
      length(azurerm_role_assignment.plan_copies_reader) == 0 &&
      length(azurerm_role_assignment.teardown_copies) == 0
    )
    error_message = "The copies group must stay off unless copies_group is true."
  }

  assert {
    condition     = length(azurerm_role_assignment.uami_workspace) == 0
    error_message = "Workspace roles must stay off unless workspace_roles lists a role."
  }

  assert {
    condition     = length(azurerm_role_assignment.uami_group) == 0
    error_message = "Group roles must stay off unless group_roles lists a role."
  }

  assert {
    condition = (
      length(azurerm_user_assigned_identity.sql_admin) == 0 &&
      length(azurerm_federated_identity_credential.sql_admin) == 0
    )
    error_message = "The SQL admin identity must stay off unless sql_admin is true."
  }
}

run "assigns_workspace_role_when_listed" {
  command = plan

  variables {
    workspace_roles = ["Log Analytics Data Reader"]
  }

  assert {
    condition = (
      length(azurerm_role_assignment.uami_workspace) == 1 &&
      azurerm_role_assignment.uami_workspace["Log Analytics Data Reader"].role_definition_name == "Log Analytics Data Reader" &&
      azurerm_role_assignment.uami_workspace["Log Analytics Data Reader"].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-platform-zeon01/providers/Microsoft.OperationalInsights/workspaces/log-platform-zeon01"
    )
    error_message = "uami must get the listed workspace role on log-platform-<suffix> only."
  }
}

run "assigns_group_role_when_listed" {
  command = plan

  variables {
    group_roles = ["Storage Blob Data Owner"]
  }

  assert {
    condition = (
      length(azurerm_role_assignment.uami_group) == 1 &&
      azurerm_role_assignment.uami_group["Storage Blob Data Owner"].role_definition_name == "Storage Blob Data Owner" &&
      azurerm_role_assignment.uami_group["Storage Blob Data Owner"].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01"
    )
    error_message = "uami must get the listed group role on the lab group only."
  }
}

run "assigns_inventory_group_roles_when_listed" {
  command = plan

  variables {
    group_roles = [
      "Azure Service Bus Data Sender",
      "Azure Service Bus Data Receiver",
      "Cognitive Services OpenAI User",
      "Storage Blob Data Owner",
      "Monitoring Metrics Publisher",
    ]
  }

  assert {
    condition = (
      length(azurerm_role_assignment.uami_group) == 5 &&
      azurerm_role_assignment.uami_group["Azure Service Bus Data Sender"].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01" &&
      azurerm_role_assignment.uami_group["Azure Service Bus Data Receiver"].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01" &&
      azurerm_role_assignment.uami_group["Cognitive Services OpenAI User"].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01"
    )
    error_message = "uami must get the five inventory group roles on the lab group only."
  }
}

run "creates_sql_admin_when_flag_true" {
  command = plan

  variables {
    sql_admin = true
  }

  assert {
    condition = (
      length(azurerm_user_assigned_identity.sql_admin) == 1 &&
      azurerm_user_assigned_identity.sql_admin[0].name == "id-sqladmin-costdash"
    )
    error_message = "sql_admin must create id-sqladmin-<name>."
  }

  assert {
    condition = (
      length(azurerm_federated_identity_credential.sql_admin) == 1 &&
      azurerm_federated_identity_credential.sql_admin[0].subject == "repo:example@1/example@2:environment:lab-apply-costdash" &&
      azurerm_federated_identity_credential.sql_admin[0].user_assigned_identity_id == azurerm_user_assigned_identity.sql_admin[0].id
    )
    error_message = "The SQL admin identity must trust lab-apply-<name> only."
  }
}

run "assigns_metrics_publisher_group_role_when_listed" {
  command = plan

  variables {
    group_roles = ["Monitoring Metrics Publisher"]
  }

  assert {
    condition = (
      length(azurerm_role_assignment.uami_group) == 1 &&
      azurerm_role_assignment.uami_group["Monitoring Metrics Publisher"].role_definition_name == "Monitoring Metrics Publisher" &&
      azurerm_role_assignment.uami_group["Monitoring Metrics Publisher"].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-costdash-zeon01"
    )
    error_message = "uami must get Monitoring Metrics Publisher on the lab group only."
  }
}

run "rejects_group_role_outside_allow_list" {
  command = plan

  variables {
    group_roles = ["Owner"]
  }

  expect_failures = [
    var.group_roles,
  ]
}

run "rejects_workspace_role_outside_allow_list" {
  command = plan

  variables {
    workspace_roles = ["Owner"]
  }

  expect_failures = [
    var.workspace_roles,
  ]
}

run "assigns_callback_url_when_flag_true" {
  command = plan

  variables {
    callback_url_access = true
  }

  assert {
    condition = (
      length(azurerm_role_assignment.plan_callback_url) == 1 &&
      azurerm_role_assignment.plan_callback_url[0].role_definition_id == var.callback_url_role_definition_id
    )
    error_message = "id-plan must get the callback URL role on the lab group when the flag is true."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.teardown_callback_url) == 1 &&
      azurerm_role_assignment.teardown_callback_url[0].role_definition_id == var.callback_url_role_definition_id &&
      azurerm_role_assignment.teardown_group.role_definition_id == var.teardown_role_definition_id
    )
    error_message = "id-teardown must get the callback URL role on the lab group, and keep the Lab Teardown role."
  }
}

run "assigns_app_settings_read_when_flag_true" {
  command = plan

  variables {
    app_settings_read = true
  }

  assert {
    condition = (
      length(azurerm_role_assignment.plan_app_settings_read) == 1 &&
      azurerm_role_assignment.plan_app_settings_read[0].role_definition_id == var.app_settings_read_role_definition_id
    )
    error_message = "id-plan must get the app settings read role on the lab group when the flag is true."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.teardown_app_settings_read) == 1 &&
      azurerm_role_assignment.teardown_app_settings_read[0].role_definition_id == var.app_settings_read_role_definition_id &&
      azurerm_role_assignment.teardown_group.role_definition_id == var.teardown_role_definition_id
    )
    error_message = "id-teardown must get the app settings read role on the lab group, and keep the Lab Teardown role."
  }
}

run "assigns_platform_links_when_flag_true" {
  command = plan

  variables {
    platform_links = true
  }

  assert {
    condition = (
      length(azurerm_role_assignment.workload_platform_action_group) == 1 &&
      azurerm_role_assignment.workload_platform_action_group[0].role_definition_id == var.platform_links_role_definition_id &&
      azurerm_role_assignment.workload_platform_action_group[0].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-platform-zeon01/providers/microsoft.insights/actionGroups/ag-platform-zeon01"
    )
    error_message = "id-workload must get the platform links role on the platform action group when the flag is true."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.workload_platform_connection) == 1 &&
      azurerm_role_assignment.workload_platform_connection[0].role_definition_id == var.platform_links_role_definition_id &&
      azurerm_role_assignment.workload_platform_connection[0].scope == "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-platform-zeon01/providers/Microsoft.Web/connections/outlook-platform-zeon01"
    )
    error_message = "id-workload must get the platform links role on the Outlook connection when the flag is true."
  }
}

run "assigns_network_teardown_when_flag_true" {
  command = plan

  variables {
    network_teardown = true
  }

  assert {
    condition = (
      length(azurerm_role_assignment.teardown_network) == 1 &&
      azurerm_role_assignment.teardown_network[0].role_definition_id == var.network_teardown_role_definition_id &&
      azurerm_role_assignment.teardown_group.role_definition_id == var.teardown_role_definition_id
    )
    error_message = "id-teardown must get the network teardown role on the lab group, and keep the Lab Teardown role."
  }
}

run "creates_copies_group_when_flag_true" {
  command = plan

  variables {
    name         = "disk"
    copies_group = true
  }

  assert {
    condition     = azurerm_resource_group.copies[0].name == "rg-diskcopies-zeon01"
    error_message = "The copies group name must be rg-diskcopies-<suffix>."
  }

  assert {
    condition = (
      azurerm_resource_group.copies[0].tags["owner"] == "zeon" &&
      azurerm_resource_group.copies[0].tags["project"] == "azure-landing-zone-pipeline" &&
      azurerm_resource_group.copies[0].tags["expires-on"] == "2026-12-31" &&
      length(azurerm_resource_group.copies[0].tags) == 3
    )
    error_message = "The copies group must have owner, project, and expires-on tags."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.plan_copies_reader) == 1 &&
      azurerm_role_assignment.plan_copies_reader[0].role_definition_name == "Reader" &&
      length(azurerm_role_assignment.teardown_copies) == 1 &&
      azurerm_role_assignment.teardown_copies[0].role_definition_id == var.teardown_role_definition_id
    )
    error_message = "The copies group must get Reader for the plan identity and Lab Teardown for id-teardown, and nothing else."
  }
}

run "rejects_copies_group_outside_disk" {
  command = plan

  variables {
    copies_group = true
  }

  expect_failures = [
    var.copies_group,
  ]
}

run "rejects_bad_name" {
  command = plan

  variables {
    name = "NO"
  }

  expect_failures = [
    var.name,
  ]
}

run "rejects_bad_date" {
  command = plan

  variables {
    expires_on = "31-12-2026"
  }

  expect_failures = [
    var.expires_on,
  ]
}

run "rejects_role_outside_allow_list" {
  command = plan

  variables {
    subscription_roles = ["Owner"]
  }

  expect_failures = [
    var.subscription_roles,
  ]
}
