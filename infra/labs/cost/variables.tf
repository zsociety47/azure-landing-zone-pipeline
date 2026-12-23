# Names match the other roots. The email has no default:
# the pipeline will pass it from the ALERT_EMAIL secret.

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
  description = "Existing platform resource group. Holds the Outlook connection and ag-platform."
  type        = string
  default     = "rg-platform-zeon01"
}

variable "outlook_connection_name" {
  description = "Name of the existing Outlook.com API connection in the platform resource group. Not its id."
  type        = string
  default     = "outlook-platform-zeon01"
}

variable "alert_email" {
  description = "Inbox for the Logic App email. Set from the GitHub secret ALERT_EMAIL."
  type        = string
  sensitive   = true
}
