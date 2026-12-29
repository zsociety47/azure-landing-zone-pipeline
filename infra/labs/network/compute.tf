# Two test machines, no public IP. A company would use Bastion with
# session recording. This proof uses Run Command, and only while the
# firewall is on. The SSH key is generated here and never written to
# a file in the repo. Nobody logs in with it.

resource "tls_private_key" "records" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "tls_private_key" "reporting" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "azurerm_network_interface" "records" {
  name                = "nic-records"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags

  ip_configuration {
    name                          = "ipconfig"
    subnet_id                     = azurerm_subnet.records.id
    private_ip_address_allocation = "Dynamic"
  }
}

resource "azurerm_network_interface" "reporting" {
  name                = "nic-reporting"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags

  ip_configuration {
    name                          = "ipconfig"
    subnet_id                     = azurerm_subnet.reporting.id
    private_ip_address_allocation = "Dynamic"
  }
}

resource "azurerm_linux_virtual_machine" "records" {
  name                            = "vm-records"
  location                        = data.azurerm_resource_group.lab.location
  resource_group_name             = data.azurerm_resource_group.lab.name
  size                            = local.machine_size
  admin_username                  = local.admin_username
  disable_password_authentication = true
  network_interface_ids           = [azurerm_network_interface.records.id]
  tags                            = local.tags

  admin_ssh_key {
    username   = local.admin_username
    public_key = tls_private_key.records.public_key_openssh
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts"
    version   = "latest"
  }

  # The first apply failed because this machine started while the subnet
  # was still updating from the network security group and route table links.
  depends_on = [
    azurerm_subnet_network_security_group_association.records,
    azurerm_subnet_route_table_association.records,
  ]
}

resource "azurerm_linux_virtual_machine" "reporting" {
  name                            = "vm-reporting"
  location                        = data.azurerm_resource_group.lab.location
  resource_group_name             = data.azurerm_resource_group.lab.name
  size                            = local.machine_size
  admin_username                  = local.admin_username
  disable_password_authentication = true
  network_interface_ids           = [azurerm_network_interface.reporting.id]
  tags                            = local.tags

  admin_ssh_key {
    username   = local.admin_username
    public_key = tls_private_key.reporting.public_key_openssh
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts"
    version   = "latest"
  }

  depends_on = [
    azurerm_subnet_network_security_group_association.reporting,
    azurerm_subnet_route_table_association.reporting,
  ]
}
