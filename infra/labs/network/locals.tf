# expires-on comes from the lab list, so it is not typed twice.
# Address ranges match docs/plan/network-build.md section 1.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.network.expires_on
  }

  records_storage_account_name = "strecords${var.name_suffix}"
  flow_storage_account_name    = "stflow${var.name_suffix}"
  records_container_name       = "files"
  blob_dns_zone_name           = "privatelink.blob.core.windows.net"

  hub_prefix                = "10.80.0.0/24"
  firewall_prefix           = "10.80.0.0/26"
  firewall_mgmt_prefix      = "10.80.0.64/26"
  records_prefix            = "10.80.1.0/24"
  records_workload_prefix   = "10.80.1.0/26"
  records_store_prefix      = "10.80.1.64/26"
  reporting_prefix          = "10.80.2.0/24"
  reporting_workload_prefix = "10.80.2.0/26"

  machine_size   = "Standard_B2als_v2"
  admin_username = "azureuser"
  firewall_count = var.firewall_enabled ? 1 : 0
}
