# State lives in the shared account, in its own container.
# Entra ID sign-in only. No account key.
# This root does not read the platform root's state.

terraform {
  backend "azurerm" {
    resource_group_name  = "rg-tfstate-zeon01"
    storage_account_name = "sttfstatezeon01"
    container_name       = "tfstate-management"
    key                  = "landing-zone-management.tfstate"
    use_azuread_auth     = true
  }
}
