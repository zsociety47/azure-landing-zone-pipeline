# Names match the other roots. Email and phone have no default:
# the pipeline will pass them from GitHub secrets.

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

variable "platform_resource_group_name" {
  description = "Existing platform resource group. Holds log-platform."
  type        = string
  default     = "rg-platform-zeon01"
}

variable "alert_email" {
  description = "Inbox for uptime alerts. Set from the GitHub secret ALERT_EMAIL."
  type        = string
  sensitive   = true
}

variable "alert_phone" {
  description = "Phone number for uptime text alerts, digits only. Set from the GitHub secret ALERT_PHONE."
  type        = string
  sensitive   = true
}

variable "alert_phone_country_code" {
  description = "Country code for the uptime text alerts. 1 is the United States."
  type        = string
  default     = "1"
}

variable "web_test_enabled" {
  description = "When true, create the Azure standard web test and its 3-of-5 alert. Off except on lab days."
  type        = bool
  default     = false
}
