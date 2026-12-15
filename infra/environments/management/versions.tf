# Management root. GitHub Actions plans and applies this folder.
# Defender for Cloud is not managed here.
# The remote backend is in backend.tf.

terraform {
  required_version = "~> 1.15.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 5.10.0"
    }
  }
}
