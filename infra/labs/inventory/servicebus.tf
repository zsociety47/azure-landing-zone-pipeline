# Basic namespace. Local auth off, so send and receive use Microsoft
# Entra and the Azure Service Bus Data Sender / Receiver roles.
# Failed sales dead-letter after three tries.

# This lab is torn down on purpose, so prevent_destroy stays off.
resource "azurerm_servicebus_namespace" "inventory" { # tflint-ignore: azurerm_resources_missing_prevent_destroy
  name                = local.servicebus_namespace_name
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  sku                 = "Basic"
  local_auth_enabled  = false
  minimum_tls_version = "1.2"
  tags                = local.tags
}

# tflint-ignore: azurerm_resources_missing_prevent_destroy
resource "azurerm_servicebus_queue" "sales" {
  name         = local.sales_queue_name
  namespace_id = azurerm_servicebus_namespace.inventory.id

  max_delivery_count = 3
}
