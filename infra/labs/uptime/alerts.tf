# Own action group. Email and text come from sensitive variables.
# This lab does not use the platform action group.

resource "azurerm_monitor_action_group" "uptime" {
  name                = local.action_group_name
  resource_group_name = data.azurerm_resource_group.lab.name
  short_name          = "uptime"

  email_receiver {
    name                    = "email"
    email_address           = var.alert_email
    use_common_alert_schema = true
  }

  sms_receiver {
    name         = "text"
    country_code = var.alert_phone_country_code
    phone_number = var.alert_phone
  }

  tags = local.tags
}

# Scoped to Application Insights so the apply identity needs no
# workspace role. Query validation stays on, so Azure checks the
# traces query at apply. auto_mitigation_enabled makes it stateful.
# Whether an empty component accepts that create is proved by the first apply.
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "page_down" {
  name                = local.page_down_alert_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location

  evaluation_frequency    = "PT5M"
  window_duration         = "PT10M"
  scopes                  = [azurerm_application_insights.uptime.id]
  severity                = 2
  description             = "A monitored page failed its status or content check. The query result names the target."
  display_name            = local.page_down_alert_name
  enabled                 = true
  skip_query_validation   = false
  auto_mitigation_enabled = true

  criteria {
    query                   = local.page_down_query
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0

    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }

  action {
    action_groups = [azurerm_monitor_action_group.uptime.id]
  }

  tags = local.tags
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "checks_stopped" {
  name                = local.checks_stopped_alert_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location

  evaluation_frequency    = "PT5M"
  window_duration         = "PT15M"
  scopes                  = [azurerm_application_insights.uptime.id]
  severity                = 2
  description             = "No uptime check line arrived in the last 15 minutes."
  display_name            = local.checks_stopped_alert_name
  enabled                 = true
  skip_query_validation   = false
  auto_mitigation_enabled = true

  criteria {
    query                   = local.checks_stopped_query
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0

    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }

  action {
    action_groups = [azurerm_monitor_action_group.uptime.id]
  }

  tags = local.tags
}
