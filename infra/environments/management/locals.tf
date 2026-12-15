# Same tags as the platform root. This group stays up, so there is
# no expires-on tag. No timestamp().

locals {
  tags = {
    owner   = var.owner
    project = var.project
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
