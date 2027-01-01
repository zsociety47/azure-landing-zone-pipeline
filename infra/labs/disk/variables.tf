# Names match the other roots. backup_instance_enabled defaults to
# false. The first disk apply leaves it false. Turn it on in
# disk.auto.tfvars.json only after the vault identity holds the disk
# backup roles.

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
  description = "Existing platform resource group. Holds ag-platform."
  type        = string
  default     = "rg-platform-zeon01"
}

variable "backup_instance_enabled" {
  description = "Create the disk backup instance. Default false. Set true only after the vault roles exist."
  type        = bool
  default     = false
}
