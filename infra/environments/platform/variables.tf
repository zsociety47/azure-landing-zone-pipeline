# Stage 1 of decision 18. Later stages add their own variables.

variable "location" {
  description = "Azure region for the platform group, the workspace, and vended labs."
  type        = string
  default     = "East US"
}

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
  description = "Platform resource group. Holds the workspace, the action group, and id-platform."
  type        = string
  default     = "rg-platform-zeon01"
}

variable "state_resource_group_name" {
  description = "Existing group that holds the shared state account."
  type        = string
  default     = "rg-tfstate-zeon01"
}

variable "state_storage_account_name" {
  description = "Existing storage account for Terraform state blobs."
  type        = string
  default     = "sttfstatezeon01"
}

variable "state_container_name" {
  description = "The landing zone's own state container. Other projects do not use it."
  type        = string
  default     = "tfstate-landingzone"
}

variable "management_state_container_name" {
  description = "State container for the management root. id-platform can write it. id-platform-plan can read it. Applied with this root, by hand."
  type        = string
  default     = "tfstate-management"
}

variable "labs_state_container_name" {
  description = "State container for the labs root. id-labs can write it. id-platform-plan can read it. Applied with this root, by hand."
  type        = string
  default     = "tfstate-labs"
}

variable "lab_state_resource_group_name" {
  description = "Group for lab Terraform state. Separate from the locked platform state group."
  type        = string
  default     = "rg-labstate-zeon01"
}

variable "lab_state_storage_account_name" {
  description = "Storage account for lab state. One container per lab."
  type        = string
  default     = "stlabstatezeon01"
}

variable "github_repository" {
  description = "This repository, as owner/name. Used in the platform identity's federated credentials."
  type        = string
  default     = "zsociety47/azure-landing-zone-pipeline"
}

variable "github_owner_id" {
  description = "Numeric GitHub owner id. Public. Same owner number Project 7 already publishes. Not an Azure client id."
  type        = string
  default     = "122703085"
}

variable "github_repository_id" {
  description = "Numeric GitHub repository id for this repo. Public. Not an Azure client id."
  type        = string
  default     = "1491779275"
}

variable "github_environment_name" {
  description = "GitHub environment on the apply job. The apply credential's subject matches this name. The plan job must not set an environment."
  type        = string
  default     = "platform-apply"
}

variable "labs_environment_name" {
  description = "GitHub environment on the labs apply job. The id-labs credential's subject matches this name."
  type        = string
  default     = "labs-apply"
}
