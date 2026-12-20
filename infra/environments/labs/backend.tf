# State lives in the shared account, in the labs container.
# Entra ID sign-in only. No account key.
# This root does not read the platform or management state.

terraform {
  backend "azurerm" {
    resource_group_name  = "rg-tfstate-zeon01"
    storage_account_name = "sttfstatezeon01"
    container_name       = "tfstate-labs"
    key                  = "landing-zone-labs.tfstate"
    use_azuread_auth     = true
  }
}
