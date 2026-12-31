# One module call is one lab. The labs root will pass these in.

variable "name" {
  description = "Short lab name. Lowercase letters and digits, 3 to 12 characters."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{3,12}$", var.name))
    error_message = "name is lowercase letters and digits, 3 to 12 characters."
  }
}

variable "expires_on" {
  description = "Date the lab may be swept, YYYY-MM-DD. Type the date in the pull request. Do not use timestamp()."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", var.expires_on)) && can(formatdate("YYYY-MM-DD", "${var.expires_on}T00:00:00Z"))
    error_message = "expires_on is a real date in the form YYYY-MM-DD."
  }
}

variable "subscription_roles" {
  description = "Roles for uami-<name> at subscription scope."
  type        = set(string)
  default     = []

  # Azure's grant condition on id-labs is the real guard.
  # This list must match grantable_role_names in infra/environments/platform/locals.tf.
  validation {
    condition = alltrue([
      for role in var.subscription_roles : contains([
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
      ], role)
    ])
    error_message = "Each subscription role must be on the allow-list that matches grantable_role_names."
  }
}

variable "workspace_roles" {
  description = "Roles for uami-<name> on the platform Log Analytics workspace only."
  type        = set(string)
  default     = []

  # Same allow-list as subscription_roles. The workspace scope is the extra limit.
  validation {
    condition = alltrue([
      for role in var.workspace_roles : contains([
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
      ], role)
    ])
    error_message = "Each workspace role must be on the allow-list that matches grantable_role_names."
  }
}

variable "group_roles" {
  description = "Roles for uami-<name> on this lab resource group only."
  type        = set(string)
  default     = []

  # Same allow-list as subscription_roles. The lab group is the extra limit.
  validation {
    condition = alltrue([
      for role in var.group_roles : contains([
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
      ], role)
    ])
    error_message = "Each group role must be on the allow-list that matches grantable_role_names."
  }
}

variable "network_teardown" {
  description = "When true, give id-teardown the network teardown role on this lab group, so destroy can detach subnet associations."
  type        = bool
  default     = false
}

variable "copies_group" {
  description = "When true, create rg-<name>copies-<suffix> for disk backup copies. Used only by the disk lab."
  type        = bool
  default     = false

  validation {
    condition     = var.copies_group == false || var.name == "disk"
    error_message = "copies_group is used only by the disk lab."
  }
}

variable "network_teardown_role_definition_id" {
  description = "Role definition id of the Lab Network Teardown custom role. Do not print it."
  type        = string
  sensitive   = true
}

variable "sql_admin" {
  description = "When true, create id-sqladmin-<name> with GitHub sign-in from lab-apply-<name> only. No Azure roles."
  type        = bool
  default     = false
}

variable "location" {
  description = "Azure region for the lab resource group and its identities."
  type        = string
}

variable "name_suffix" {
  description = "Owner and number on the resource group name. This proof uses zeon01."
  type        = string
}

variable "owner" {
  description = "Owner tag."
  type        = string
}

variable "project" {
  description = "Project tag."
  type        = string
}

variable "subscription_id" {
  description = "Subscription id used as the scope for uami subscription roles. Do not print it."
  type        = string
  sensitive   = true
}

variable "github_repository_subject_prefix" {
  description = "The repo:<owner>@<id>/<name>@<id> part of the GitHub OpenID Connect subject."
  type        = string
}

variable "lab_state_storage_account_id" {
  description = "Resource id of the lab state storage account. Do not print it."
  type        = string
  sensitive   = true
}

variable "teardown_principal_id" {
  description = "Principal id of id-teardown. Do not print it."
  type        = string
  sensitive   = true
}

variable "teardown_role_definition_id" {
  description = "Role definition id of the Lab Teardown custom role. Do not print it."
  type        = string
  sensitive   = true
}

variable "callback_url_access" {
  description = "When true, give the plan and teardown identities the callback URL role on this lab group."
  type        = bool
  default     = false
}

variable "app_settings_read" {
  description = "When true, give the plan and teardown identities the app settings read role on this lab group."
  type        = bool
  default     = false
}

variable "app_settings_read_role_definition_id" {
  description = "Role definition id of the Lab App Settings Read custom role. Do not print it."
  type        = string
  sensitive   = true
}

variable "callback_url_role_definition_id" {
  description = "Role definition id of the Lab Callback URL custom role. Do not print it."
  type        = string
  sensitive   = true
}

variable "platform_links" {
  description = "When true, give the apply identity the platform links role on the action group and the Outlook connection."
  type        = bool
  default     = false
}

variable "platform_links_role_definition_id" {
  description = "Role definition id of the Lab Platform Links custom role. Do not print it."
  type        = string
  sensitive   = true
}
