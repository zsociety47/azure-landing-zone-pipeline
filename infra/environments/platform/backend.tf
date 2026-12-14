# State lives in the shared account that layer 0 describes.
# Entra ID sign-in only. No account key.
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-tfstate-zeon01"
    storage_account_name = "sttfstatezeon01"
    container_name       = "tfstate-landingzone"
    key                  = "landing-zone-platform.tfstate"
    use_azuread_auth     = true
  }
}
