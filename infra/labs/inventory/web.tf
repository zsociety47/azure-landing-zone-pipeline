# Linux F1 web app. Built-in Microsoft Entra sign-in, no client secret.
# /health stays open. Owner-only access is the app registration's
# assignment-required setting, done once by hand. The client id comes
# from a GitHub secret, not a file.

resource "azurerm_service_plan" "web" {
  name                = local.web_plan_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  os_type             = "Linux"
  sku_name            = "F1"
  tags                = local.tags
}

# F1 does not keep the process warm, so auto heal stays off.
resource "azurerm_linux_web_app" "inventory" { # tflint-ignore: azurerm_app_service_missing_auto_heal_setting
  name                = local.web_app_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  service_plan_id     = azurerm_service_plan.web.id
  https_only          = true

  webdeploy_publish_basic_authentication_enabled = false
  ftp_publish_basic_authentication_enabled       = false

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.inventory.id]
  }

  site_config {
    always_on        = false
    app_command_line = "gunicorn --bind=0.0.0.0 --timeout 600 --error-logfile - --access-logfile - --log-level info app:app"
    application_stack {
      python_version = "3.13"
    }
  }

  app_settings = {
    APPLICATIONINSIGHTS_CONNECTION_STRING     = azurerm_application_insights.inventory.connection_string
    APPLICATIONINSIGHTS_AUTHENTICATION_STRING = "Authorization=AAD;ClientId=${data.azurerm_user_assigned_identity.inventory.client_id}"
    AZURE_CLIENT_ID                           = data.azurerm_user_assigned_identity.inventory.client_id
    OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID    = data.azurerm_user_assigned_identity.inventory.client_id
    SQL_SERVER                                = azurerm_mssql_server.inventory.fully_qualified_domain_name
    SQL_DATABASE                              = azurerm_mssql_database.inventory.name
    SQL_IDENTITY_CLIENT_ID                    = data.azurerm_user_assigned_identity.inventory.client_id
    SERVICEBUS_NAMESPACE                      = "${azurerm_servicebus_namespace.inventory.name}.servicebus.windows.net"
    SALES_QUEUE                               = azurerm_servicebus_queue.sales.name
    SCM_DO_BUILD_DURING_DEPLOYMENT            = "true"
  }

  auth_settings_v2 {
    auth_enabled           = true
    require_authentication = true
    unauthenticated_action = "RedirectToLoginPage"
    default_provider       = "azureactivedirectory"
    excluded_paths         = ["/health"]
    require_https          = true

    active_directory_v2 {
      client_id                  = var.web_app_client_id
      tenant_auth_endpoint       = "https://login.microsoftonline.com/${data.azurerm_client_config.current.tenant_id}/v2.0"
      client_secret_setting_name = "OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID"
      allowed_audiences          = ["api://${var.web_app_client_id}"]
    }

    login {
      token_store_enabled = true
    }
  }

  tags = local.tags
}
