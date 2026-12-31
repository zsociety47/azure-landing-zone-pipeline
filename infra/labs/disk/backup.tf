# Backup vault for the test disk. Soft delete and immutability stay
# off so teardown can finish the same day. A real health system keeps
# both on. Disk copies are snapshots in rg-diskcopies-zeon01. The
# vault identity, not id-workload-disk, needs Disk Backup Reader on
# the disk and Disk Snapshot Contributor on the copies group. Those
# grants are made by the labs root. The backup instance is created
# when backup_instance_enabled is true.

resource "azurerm_data_protection_backup_vault" "disk" {
  name                = "bvault-disk"
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  datastore_type      = "VaultStore"
  redundancy          = "LocallyRedundant"
  soft_delete         = "Off"
  immutability        = "Disabled"
  tags                = local.tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_data_protection_backup_policy_disk" "hourly" {
  name     = "policy-disk-hourly"
  vault_id = azurerm_data_protection_backup_vault.disk.id

  backup_repeating_time_intervals = ["R/2026-12-31T00:00:00+00:00/PT1H"]
  default_retention_duration      = "P7D"
  time_zone                       = "UTC"
}

resource "azurerm_data_protection_backup_instance_disk" "data" {
  count = local.instance_count

  name                         = "backup-disk-data"
  location                     = azurerm_data_protection_backup_vault.disk.location
  vault_id                     = azurerm_data_protection_backup_vault.disk.id
  disk_id                      = azurerm_managed_disk.data.id
  snapshot_resource_group_name = local.copies_group
  backup_policy_id             = azurerm_data_protection_backup_policy_disk.hourly.id
}
