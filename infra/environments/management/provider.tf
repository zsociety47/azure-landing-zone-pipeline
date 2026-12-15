# Signs in with the operator's login for a laptop plan, or with
# OpenID Connect when GitHub Actions sets ARM_USE_OIDC.
# The subscription id comes from that login. It is not written here.
# resource_provider_registrations = none means plan does not
# register providers.

provider "azurerm" {
  resource_provider_registrations = "none"
  storage_use_azuread             = true
  features {}
}
