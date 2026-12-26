# Workspace-based Application Insights. The workspace id is built from
# names: no lab identity can read rg-platform-zeon01. Local auth off,
# so telemetry must use the managed identity.

resource "azurerm_application_insights" "inventory" {
  name                         = local.insights_name
  location                     = data.azurerm_resource_group.lab.location
  resource_group_name          = data.azurerm_resource_group.lab.name
  application_type             = "web"
  workspace_id                 = local.platform_workspace_id
  local_authentication_enabled = false
  tags                         = local.tags
}
