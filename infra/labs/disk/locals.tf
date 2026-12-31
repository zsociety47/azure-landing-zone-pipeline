# expires-on comes from the lab list, so it is not typed twice.
# Standard_D2als_v6 is the cheapest East US size that fits current
# quota. Burstable B-series sizes are either blocked for this
# subscription or have family quota 0. A company would request the
# cheaper burstable quota.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.disk.expires_on
  }

  disk_prefix    = "10.90.0.0/24"
  disk_subnet    = "10.90.0.0/26"
  machine_size   = "Standard_D2als_v6"
  admin_username = "azureuser"
  copies_group   = "rg-diskcopies-${var.name_suffix}"
  instance_count = var.backup_instance_enabled ? 1 : 0

  platform_action_group_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/microsoft.insights/actionGroups/ag-platform-${var.name_suffix}"
}
