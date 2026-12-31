# Vault roles for disk backup. The disk lab sets disk_backup_roles.
# Off by default. With the flag off, this file looks up nothing, so a
# torn-down disk lab cannot break the labs run. Turn the flag off and
# apply this root BEFORE tearing the disk lab down.
#
# The vault identity needs exactly three roles: Disk Backup Reader on
# the test disk, Disk Snapshot Contributor on the copies group, and
# Disk Restore Operator on the disk lab group. The backup instance
# stays off. This file does not switch it on.

locals {
  disk_backup_roles = try(var.labs["disk"].disk_backup_roles, false)
  disk_group_name   = "rg-disk-${var.name_suffix}"
  copies_group_name = "rg-diskcopies-${var.name_suffix}"
}

data "azurerm_data_protection_backup_vault" "disk" {
  count = local.disk_backup_roles ? 1 : 0

  name                = "bvault-disk"
  resource_group_name = local.disk_group_name
}

data "azurerm_managed_disk" "disk_data" {
  count = local.disk_backup_roles ? 1 : 0

  name                = "disk-data"
  resource_group_name = local.disk_group_name
}

data "azurerm_resource_group" "disk" {
  count = local.disk_backup_roles ? 1 : 0

  name = local.disk_group_name
}

data "azurerm_resource_group" "disk_copies" {
  count = local.disk_backup_roles ? 1 : 0

  name = local.copies_group_name
}

resource "azurerm_role_assignment" "vault_disk_backup_reader" {
  count = local.disk_backup_roles ? 1 : 0

  scope                            = data.azurerm_managed_disk.disk_data[0].id
  role_definition_name             = "Disk Backup Reader"
  principal_id                     = data.azurerm_data_protection_backup_vault.disk[0].identity[0].principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Vault identity reads disk-data for backup."
}

resource "azurerm_role_assignment" "vault_disk_snapshot_contributor" {
  count = local.disk_backup_roles ? 1 : 0

  scope                            = data.azurerm_resource_group.disk_copies[0].id
  role_definition_name             = "Disk Snapshot Contributor"
  principal_id                     = data.azurerm_data_protection_backup_vault.disk[0].identity[0].principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Vault identity writes disk copies in the copies group."
}

resource "azurerm_role_assignment" "vault_disk_restore_operator" {
  count = local.disk_backup_roles ? 1 : 0

  scope                            = data.azurerm_resource_group.disk[0].id
  role_definition_name             = "Disk Restore Operator"
  principal_id                     = data.azurerm_data_protection_backup_vault.disk[0].identity[0].principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
  description                      = "Vault identity restores a disk into the disk lab group."
}
