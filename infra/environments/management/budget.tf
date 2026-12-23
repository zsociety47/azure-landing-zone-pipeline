# 25 a month. Actual spend, at 25, 50, 80 and 100 percent.
# The start date is ignored after the first apply so a later plan
# does not try to move it.

resource "azurerm_consumption_budget_subscription" "platform" {
  name            = "budget-platform-${var.name_suffix}"
  subscription_id = data.azurerm_subscription.current.id
  amount          = 25
  time_grain      = "Monthly"

  time_period {
    start_date = var.budget_start_date
  }

  dynamic "notification" {
    for_each = toset([25, 50, 80, 100])
    content {
      enabled        = true
      threshold      = notification.value
      operator       = "GreaterThanOrEqualTo"
      threshold_type = "Actual"
      contact_emails = [var.alert_email]
      contact_groups = length(local.lab_action_group_ids) > 0 ? local.lab_action_group_ids : null
    }
  }

  lifecycle {
    ignore_changes = [time_period[0].start_date]
  }
}
