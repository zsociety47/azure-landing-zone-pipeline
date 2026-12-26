# Names match the other roots. The email and the web app client id
# have no default: the pipeline passes them from GitHub secrets.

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

variable "data_location" {
  description = "Region for the SQL server, SQL database, web plan, and web app. East US refused SQL and F1 quota on 26 December."
  type        = string
  default     = "westus3"

  validation {
    condition     = length(trimspace(var.data_location)) > 0
    error_message = "data_location is empty."
  }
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

variable "web_app_client_id" {
  description = "Application (client) id of the owner's one-time web app registration. Set from the GitHub secret WEB_APP_CLIENT_ID. Not written in a file."
  type        = string
  sensitive   = true

  validation {
    condition     = length(trimspace(var.web_app_client_id)) > 0
    error_message = "web_app_client_id is empty. Set WEB_APP_CLIENT_ID."
  }
}
