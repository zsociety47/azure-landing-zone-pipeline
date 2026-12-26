# Client ids are sensitive. Do not print them.
# uami_principal_id is not sensitive.

output "plan_client_id" {
  description = "Client id of id-plan-<name>. Do not print it."
  value       = azurerm_user_assigned_identity.plan.client_id
  sensitive   = true
}

output "workload_client_id" {
  description = "Client id of id-workload-<name>. Do not print it."
  value       = azurerm_user_assigned_identity.workload.client_id
  sensitive   = true
}

output "uami_client_id" {
  description = "Client id of uami-<name>. Do not print it."
  value       = azurerm_user_assigned_identity.uami.client_id
  sensitive   = true
}

output "resource_group_name" {
  description = "Lab resource group name."
  value       = azurerm_resource_group.lab.name
}

output "state_container_name" {
  description = "This lab's state container name."
  value       = azurerm_storage_container.lab.name
}

output "uami_principal_id" {
  description = "Principal id of uami-<name>."
  value       = azurerm_user_assigned_identity.uami.principal_id
}

output "sql_admin_client_id" {
  description = "Client id of id-sqladmin-<name>. Null when sql_admin is false. Do not print it."
  value       = var.sql_admin ? azurerm_user_assigned_identity.sql_admin[0].client_id : null
  sensitive   = true
}

output "sql_admin_principal_id" {
  description = "Principal id of id-sqladmin-<name>. Null when sql_admin is false."
  value       = var.sql_admin ? azurerm_user_assigned_identity.sql_admin[0].principal_id : null
}
