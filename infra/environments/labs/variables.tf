# Names and tags match the platform root. The lab list starts empty.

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

variable "location" {
  description = "Azure region for vended labs."
  type        = string
  default     = "East US"
}

variable "resource_group_name" {
  description = "Platform resource group. Holds id-teardown."
  type        = string
  default     = "rg-platform-zeon01"
}

variable "lab_state_resource_group_name" {
  description = "Group for lab Terraform state."
  type        = string
  default     = "rg-labstate-zeon01"
}

variable "lab_state_storage_account_name" {
  description = "Storage account for lab state. One container per lab."
  type        = string
  default     = "stlabstatezeon01"
}

variable "teardown_identity_name" {
  description = "Nightly teardown identity in the platform group."
  type        = string
  default     = "id-teardown"
}

variable "teardown_role_name" {
  description = "Custom teardown role name, including the owner suffix."
  type        = string
  default     = "Lab Teardown (zeon01)"
}

variable "callback_url_role_name" {
  description = "Custom callback URL role name, including the owner suffix."
  type        = string
  default     = "Lab Callback URL (zeon01)"
}

variable "app_settings_read_role_name" {
  description = "Custom app settings read role name, including the owner suffix."
  type        = string
  default     = "Lab App Settings Read (zeon01)"
}

variable "platform_links_role_name" {
  description = "Custom platform links role name, including the owner suffix."
  type        = string
  default     = "Lab Platform Links (zeon01)"
}

variable "network_teardown_role_name" {
  description = "Custom network teardown role name, including the owner suffix."
  type        = string
  default     = "Lab Network Teardown (zeon01)"
}

variable "github_repository" {
  description = "This repository, as owner/name. Used in each lab identity's federated credential."
  type        = string
  default     = "zsociety47/azure-landing-zone-pipeline"
}

variable "github_owner_id" {
  description = "Numeric GitHub owner id. Public. Not an Azure client id."
  type        = string
  default     = "122703085"
}

variable "github_repository_id" {
  description = "Numeric GitHub repository id for this repo. Public. Not an Azure client id."
  type        = string
  default     = "1491779275"
}

variable "labs" {
  description = "Labs to vend. Empty until a later pull request adds the first lab."
  type = map(object({
    expires_on          = string
    subscription_roles  = optional(set(string), [])
    workspace_roles     = optional(set(string), [])
    group_roles         = optional(set(string), [])
    callback_url_access = optional(bool, false)
    app_settings_read   = optional(bool, false)
    platform_links      = optional(bool, false)
    sql_admin           = optional(bool, false)
    network_teardown    = optional(bool, false)
    copies_group        = optional(bool, false)
    disk_backup_roles   = optional(bool, false)
  }))
  default = {}
}
