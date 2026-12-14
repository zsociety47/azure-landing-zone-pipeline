# Platform group. Logging, the action group, and id-platform live here.
# The hub does not. Stage 2 owns the hub, and it stays off.

resource "azurerm_resource_group" "platform" {
  name     = var.resource_group_name
  location = var.location
  tags     = local.tags
}
