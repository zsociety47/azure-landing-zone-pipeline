# Flex Consumption, Python 3.13, timer every 5 minutes.
# Host storage uses uami-uptime. That identity already holds
# Storage Blob Data Owner on this lab group.

resource "azurerm_service_plan" "uptime" {
  name                = local.service_plan_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  os_type             = "Linux"
  sku_name            = "FC1"
  tags                = local.tags
}

resource "azurerm_function_app_flex_consumption" "uptime" {
  name                = local.function_app_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  service_plan_id     = azurerm_service_plan.uptime.id

  storage_container_type            = "blobContainer"
  storage_container_endpoint        = "${azurerm_storage_account.host.primary_blob_endpoint}${azurerm_storage_container.deployment.name}"
  storage_authentication_type       = "UserAssignedIdentity"
  storage_user_assigned_identity_id = data.azurerm_user_assigned_identity.uptime.id

  runtime_name                                   = "python"
  runtime_version                                = "3.13"
  maximum_instance_count                         = 40
  instance_memory_in_mb                          = 2048
  https_only                                     = true
  webdeploy_publish_basic_authentication_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.uptime.id]
  }

  site_config {
    application_insights_connection_string = azurerm_application_insights.uptime.connection_string
  }

  app_settings = {
    APPLICATIONINSIGHTS_AUTHENTICATION_STRING = "Authorization=AAD;ClientId=${data.azurerm_user_assigned_identity.uptime.client_id}"
    AzureWebJobsStorage__accountName          = azurerm_storage_account.host.name
    AzureWebJobsStorage__credential           = "managedidentity"
    AzureWebJobsStorage__clientId             = data.azurerm_user_assigned_identity.uptime.client_id
    AzureWebJobsStorage__blobServiceUri       = azurerm_storage_account.host.primary_blob_endpoint
    UPTIME_TARGETS = jsonencode([
      {
        name           = "test-page"
        address        = azurerm_storage_account.page.primary_web_endpoint
        expected_words = local.expected_page_words
      }
    ])
  }

  tags = local.tags

  depends_on = [azurerm_storage_account_static_website.page]
}
