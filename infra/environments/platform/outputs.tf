# Names are safe to read. Ids and the client id are sensitive.
# Do not print the sensitive outputs.

output "resource_group_name" {
  description = "Platform resource group name."
  value       = azurerm_resource_group.platform.name
}

output "platform_identity_client_id" {
  description = "Client id of id-platform. Goes into GitHub as a secret after apply. Do not print it."
  value       = azurerm_user_assigned_identity.platform.client_id
  sensitive   = true
}

output "platform_plan_identity_client_id" {
  description = "Client id of id-platform-plan. GitHub secret AZURE_PLAN_CLIENT_ID. Do not print it."
  value       = azurerm_user_assigned_identity.platform_plan.client_id
  sensitive   = true
}

output "teardown_identity_client_id" {
  description = "Client id of id-teardown. Goes into the lab-teardown environment. Do not print it."
  value       = azurerm_user_assigned_identity.teardown.client_id
  sensitive   = true
}

output "labs_identity_client_id" {
  description = "Client id of id-labs. GitHub secret AZURE_LABS_CLIENT_ID. Do not print it."
  value       = azurerm_user_assigned_identity.labs.client_id
  sensitive   = true
}
