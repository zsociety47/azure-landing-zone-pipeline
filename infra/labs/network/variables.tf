# Names match the other roots. firewall_enabled stays false until a
# proof session. Azure Firewall cannot be stopped, so off means the
# firewall resource is not created.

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

variable "firewall_enabled" {
  description = "Create the Basic firewall, its public IPs, and the spoke routes. False leaves the route tables empty."
  type        = bool
  default     = false
}
