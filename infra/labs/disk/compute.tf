# One Ubuntu machine and one test data disk. No public IP on the
# network card. The SSH key is generated here and never written to
# a file in the repo. Nobody logs in with it. A company would use
# Bastion with session recording. This proof uses Run Command.
# Standard_D2als_v6 is the cheapest East US size that fits current
# quota. A company would request burstable quota and use that size.

resource "tls_private_key" "disk" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "azurerm_network_interface" "disk" {
  name                = "nic-disk"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags

  ip_configuration {
    name                          = "ipconfig"
    subnet_id                     = azurerm_subnet.disk.id
    private_ip_address_allocation = "Dynamic"
  }
}

resource "azurerm_linux_virtual_machine" "disk" {
  name                            = "vm-disk"
  location                        = data.azurerm_resource_group.lab.location
  resource_group_name             = data.azurerm_resource_group.lab.name
  size                            = local.machine_size
  admin_username                  = local.admin_username
  disable_password_authentication = true
  network_interface_ids           = [azurerm_network_interface.disk.id]
  tags                            = local.tags

  admin_ssh_key {
    username   = local.admin_username
    public_key = tls_private_key.disk.public_key_openssh
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts-gen2"
    version   = "latest"
  }

  depends_on = [
    azurerm_subnet_network_security_group_association.disk,
    azurerm_subnet_nat_gateway_association.disk,
  ]
}

resource "azurerm_managed_disk" "data" {
  name                 = "disk-data"
  location             = data.azurerm_resource_group.lab.location
  resource_group_name  = data.azurerm_resource_group.lab.name
  storage_account_type = "Standard_LRS"
  create_option        = "Empty"
  disk_size_gb         = 4
  tags                 = local.tags
}

resource "azurerm_virtual_machine_data_disk_attachment" "data" {
  managed_disk_id    = azurerm_managed_disk.data.id
  virtual_machine_id = azurerm_linux_virtual_machine.disk.id
  lun                = 0
  caching            = "None"
}
