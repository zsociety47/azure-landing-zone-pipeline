# Same tags as the platform root. This group stays up, so there is
# no expires-on tag. No timestamp().

locals {
  tags = {
    owner   = var.owner
    project = var.project
  }

  lab_action_group_ids = [
    for entry in var.lab_action_groups :
    "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/rg-${split("/", entry)[0]}-${var.name_suffix}/providers/Microsoft.Insights/actionGroups/${split("/", entry)[1]}"
  ]

  activity_log_categories = [
    "Administrative",
    "Security",
    "ServiceHealth",
    "Alert",
    "Recommendation",
    "Policy",
    "Autoscale",
    "ResourceHealth",
  ]
}
