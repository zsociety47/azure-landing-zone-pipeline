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

  # Built from names. Do not read the storage account: the plan identity
  # cannot list keys.
  lab_storage_blob_ids = {
    for entry in var.lab_storage_log_links :
    entry => "/subscriptions/${data.azurerm_subscription.current.subscription_id}/resourceGroups/rg-${split("/", entry)[0]}-${var.name_suffix}/providers/Microsoft.Storage/storageAccounts/${split("/", entry)[1]}/blobServices/default"
  }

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
