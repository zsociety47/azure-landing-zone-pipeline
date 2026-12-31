# Platform tags. This group stays up, so it has no expires-on tag. No timestamp().
# The sweep removes lab resources only by expires-on.
# A delete lock on the state group is added in stage 4.

locals {
  tags = {
    owner   = var.owner
    project = var.project
  }

  repository_owner = split("/", var.github_repository)[0]
  repository_name  = split("/", var.github_repository)[1]
  plan_subject     = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:ref:refs/heads/main"
  apply_subject    = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:environment:${var.github_environment_name}"
  labs_subject     = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:environment:${var.labs_environment_name}"
  teardown_subject = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:environment:lab-teardown"

  grantable_role_names = toset([
    "Reader",
    "Contributor",
    "Storage Blob Data Reader",
    "Storage Blob Data Contributor",
    "Storage Blob Data Owner",
    "Cost Management Reader",
    "Log Analytics Reader",
    "Log Analytics Data Reader",
    "Monitoring Reader",
    "Monitoring Metrics Publisher",
    "Azure Service Bus Data Sender",
    "Azure Service Bus Data Receiver",
    "Cognitive Services OpenAI User",
  ])

  # Labs pipeline only. id-platform must not grant these.
  # The vault identity needs them for disk backup and restore.
  labs_only_grantable_role_names = toset([
    "Disk Backup Reader",
    "Disk Snapshot Contributor",
    "Disk Restore Operator",
  ])
}
