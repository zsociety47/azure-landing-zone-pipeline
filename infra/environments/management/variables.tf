# Names and tags match the platform root. The email has no default:
# the pipeline passes it from the ALERT_EMAIL secret.

variable "owner" {
  description = "Owner tag. This proof uses zeon."
  type        = string
  default     = "zeon"
}

variable "project" {
  description = "Project tag. Matches this repository folder."
  type        = string
  default     = "azure-landing-zone-pipeline"
}

variable "name_suffix" {
  description = "Owner and number on top-level names. A later operator replaces zeon01 only."
  type        = string
  default     = "zeon01"
}

variable "resource_group_name" {
  description = "Existing platform resource group. This root reads it and does not create it."
  type        = string
  default     = "rg-platform-zeon01"
}

variable "alert_email" {
  description = "Email receiver for the action group and the budget alerts. Set from the GitHub secret ALERT_EMAIL."
  type        = string
  sensitive   = true
}

variable "budget_start_date" {
  description = "Start of the monthly budget. First day of a month, UTC midnight. Later plans ignore this."
  type        = string
  default     = "2026-12-01T00:00:00Z"

  validation {
    condition     = can(regex("^\\d{4}-\\d{2}-01T00:00:00Z$", var.budget_start_date))
    error_message = "Use the first day of a month at UTC midnight, for example 2026-12-01T00:00:00Z."
  }
}

variable "lab_action_groups" {
  description = "Lab action groups the platform budget notifies. Each entry is <lab>/<action group name>. Empty means email only."
  type        = list(string)
  default     = []

  validation {
    condition = alltrue([
      for entry in var.lab_action_groups :
      can(regex("^[a-z0-9]{3,12}/[a-zA-Z0-9][a-zA-Z0-9-]{0,258}[a-zA-Z0-9]$", entry))
    ])
    error_message = "Each lab_action_groups entry is <lab>/<action group name>."
  }

  validation {
    condition     = length(var.lab_action_groups) == length(toset(var.lab_action_groups))
    error_message = "lab_action_groups entries must be unique."
  }
}

variable "lab_storage_log_links" {
  description = "Lab storage accounts whose blob logs go to the platform workspace. Each entry is <lab>/<storage account name>. Empty means off."
  type        = list(string)
  default     = []

  validation {
    condition = alltrue([
      for entry in var.lab_storage_log_links :
      can(regex("^[a-z0-9]{3,12}/[a-z0-9]{3,24}$", entry))
    ])
    error_message = "Each lab_storage_log_links entry is <lab>/<storage account name>."
  }

  validation {
    condition     = length(var.lab_storage_log_links) == length(toset(var.lab_storage_log_links))
    error_message = "lab_storage_log_links entries must be unique."
  }
}

variable "network_flow_logs_enabled" {
  description = "Create the three virtual network flow logs. False until the network lab exists and Zeon turns the switch on."
  type        = bool
  default     = false
}

variable "network_firewall_logs_enabled" {
  description = "Send Azure Firewall logs to the platform workspace. False until the firewall exists."
  type        = bool
  default     = false
}

variable "disk_vault_logs_enabled" {
  description = "Send disk backup vault logs to the platform workspace. False until the vault exists and Zeon turns the switch on."
  type        = bool
  default     = false
}

variable "tag_policy_effect" {
  description = "Effect for the lab resource group tag rule. The other policies stay Audit."
  type        = string
  default     = "Deny"

  validation {
    condition     = contains(["Audit", "Deny", "Disabled"], var.tag_policy_effect)
    error_message = "Use Audit, Deny, or Disabled."
  }
}
