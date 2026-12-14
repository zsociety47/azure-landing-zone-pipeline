# Platform tags. This group stays up, so it has no expires-on tag
# and no lifetime = 1d. The sweep deletes lifetime = 1d only.
# The CanNotDelete lock is the other safeguard. No timestamp().

locals {
  tags = {
    owner   = var.owner
    project = var.project
  }

  repository_owner     = split("/", var.github_repository)[0]
  repository_name      = split("/", var.github_repository)[1]
  pull_request_subject = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:pull_request"
  apply_subject        = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:environment:${var.github_environment_name}"
  teardown_subject     = "repo:${local.repository_owner}@${var.github_owner_id}/${local.repository_name}@${var.github_repository_id}:environment:lab-teardown"

  grantable_role_names = toset([
    "Reader",
    "Contributor",
    "Storage Blob Data Reader",
    "Storage Blob Data Contributor",
    "Cost Management Reader",
    "Log Analytics Reader",
    "Log Analytics Data Reader",
    "Monitoring Reader",
  ])
}
