# Azure standard web test, lab days only. Five locations, content match,
# alert when 3 of 5 fail. Off unless web_test_enabled is true.

resource "azurerm_application_insights_standard_web_test" "page" {
  count = var.web_test_enabled ? 1 : 0

  name                    = local.web_test_name
  resource_group_name     = data.azurerm_resource_group.lab.name
  location                = data.azurerm_resource_group.lab.location
  application_insights_id = azurerm_application_insights.uptime.id
  frequency               = 300
  timeout                 = 30
  enabled                 = true
  retry_enabled           = true
  geo_locations = [
    "us-va-ash-azr",
    "us-tx-sn1-azr",
    "us-il-ch1-azr",
    "us-ca-sjc-azr",
    "us-fl-mia-edge",
  ]

  request {
    url = azurerm_storage_account.page.primary_web_endpoint
  }

  validation_rules {
    expected_status_code = 200

    content {
      content_match = local.expected_page_words
    }
  }

  tags = local.tags

  depends_on = [azurerm_storage_account_static_website.page]
}

resource "azurerm_monitor_metric_alert" "webtest" {
  count = var.web_test_enabled ? 1 : 0

  name                = local.web_test_alert_name
  resource_group_name = data.azurerm_resource_group.lab.name
  scopes = [
    azurerm_application_insights_standard_web_test.page[0].id,
    azurerm_application_insights.uptime.id,
  ]
  description = "The Azure web test failed from 3 of 5 locations."
  severity    = 2

  application_insights_web_test_location_availability_criteria {
    web_test_id           = azurerm_application_insights_standard_web_test.page[0].id
    component_id          = azurerm_application_insights.uptime.id
    failed_location_count = 3
  }

  action {
    action_group_id = azurerm_monitor_action_group.uptime.id
  }

  tags = local.tags
}
