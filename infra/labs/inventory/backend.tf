# State lives on the lab state account, in this lab's container.
# Entra ID sign-in only. No account key.
# This root does not read the platform, management, or labs state.

terraform {
  backend "azurerm" {
    resource_group_name  = "rg-labstate-zeon01"
    storage_account_name = "stlabstatezeon01"
    container_name       = "lab-inventory"
    key                  = "landing-zone-inventory.tfstate"
    use_azuread_auth     = true
  }
}
