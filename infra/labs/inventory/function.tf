# Flex Consumption, Python 3.13. Host storage uses uami-inventory.
# Queue trigger lowers stock. Daily timer at 13:00 UTC sends the
# restock email. The Logic App callback URL stays in this state.

resource "azurerm_service_plan" "function" {
  name                = local.function_plan_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  os_type             = "Linux"
  sku_name            = "FC1"
  tags                = local.tags
}

resource "azurerm_function_app_flex_consumption" "inventory" {
  name                = local.function_app_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  service_plan_id     = azurerm_service_plan.function.id

  storage_container_type            = "blobContainer"
  storage_container_endpoint        = "${azurerm_storage_account.host.primary_blob_endpoint}${azurerm_storage_container.deployment.name}"
  storage_authentication_type       = "UserAssignedIdentity"
  storage_user_assigned_identity_id = data.azurerm_user_assigned_identity.inventory.id

  runtime_name                                   = "python"
  runtime_version                                = "3.13"
  maximum_instance_count                         = 40
  instance_memory_in_mb                          = 2048
  https_only                                     = true
  webdeploy_publish_basic_authentication_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.inventory.id]
  }

  site_config {
    application_insights_connection_string = azurerm_application_insights.inventory.connection_string
  }

  app_settings = {
    APPLICATIONINSIGHTS_AUTHENTICATION_STRING     = "Authorization=AAD;ClientId=${data.azurerm_user_assigned_identity.inventory.client_id}"
    AzureWebJobsStorage__accountName              = azurerm_storage_account.host.name
    AzureWebJobsStorage__credential               = "managedidentity"
    AzureWebJobsStorage__clientId                 = data.azurerm_user_assigned_identity.inventory.client_id
    AzureWebJobsStorage__blobServiceUri           = azurerm_storage_account.host.primary_blob_endpoint
    AZURE_CLIENT_ID                               = data.azurerm_user_assigned_identity.inventory.client_id
    SQL_SERVER                                    = azurerm_mssql_server.inventory.fully_qualified_domain_name
    SQL_DATABASE                                  = azurerm_mssql_database.inventory.name
    SQL_IDENTITY_CLIENT_ID                        = data.azurerm_user_assigned_identity.inventory.client_id
    SERVICEBUS_NAMESPACE                          = "${azurerm_servicebus_namespace.inventory.name}.servicebus.windows.net"
    SALES_QUEUE                                   = azurerm_servicebus_queue.sales.name
    ServiceBusConnection__fullyQualifiedNamespace = "${azurerm_servicebus_namespace.inventory.name}.servicebus.windows.net"
    ServiceBusConnection__credential              = "managedidentity"
    ServiceBusConnection__clientId                = data.azurerm_user_assigned_identity.inventory.client_id
    OPENAI_ENDPOINT                               = azurerm_cognitive_account.inventory.endpoint
    OPENAI_DEPLOYMENT                             = azurerm_cognitive_deployment.mini.name
    LOGIC_APP_CALLBACK_URL                        = azurerm_logic_app_trigger_http_request.restock.callback_url
  }

  tags = local.tags
}
