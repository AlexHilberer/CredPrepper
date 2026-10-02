resource "azurerm_virtual_network" "private" {
  name                = "vnet-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  address_space       = ["10.42.0.0/16"]
  tags                = local.tags
}

resource "azurerm_subnet" "functions" {
  name                 = "functions"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.private.name
  address_prefixes     = ["10.42.0.0/27"]

  delegation {
    name = "functions"
    service_delegation {
      name = "Microsoft.App/environments"
    }
  }
}

resource "azurerm_subnet" "jobs" {
  name                 = "jobs"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.private.name
  address_prefixes     = ["10.42.1.0/27"]

  delegation {
    name = "jobs"
    service_delegation {
      name = "Microsoft.App/environments"
    }
  }
}

resource "azurerm_subnet" "endpoints" {
  name                 = "storage-endpoints"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.private.name
  address_prefixes     = ["10.42.2.0/27"]
}

resource "azurerm_private_dns_zone" "storage" {
  for_each            = toset(["blob", "table", "queue"])
  name                = "privatelink.${each.key}.core.windows.net"
  resource_group_name = azurerm_resource_group.main.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "storage" {
  for_each              = azurerm_private_dns_zone.storage
  name                  = "certprepper-${local.suffix}"
  resource_group_name   = azurerm_resource_group.main.name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.private.id
  tags                  = local.tags
}

resource "azurerm_private_endpoint" "storage" {
  for_each            = azurerm_private_dns_zone.storage
  name                = "pe-${local.storage_name}-${each.key}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  subnet_id           = azurerm_subnet.endpoints.id
  tags                = local.tags

  private_service_connection {
    name                           = "storage-${each.key}"
    private_connection_resource_id = azurerm_storage_account.main.id
    is_manual_connection           = false
    subresource_names              = [each.key]
  }

  private_dns_zone_group {
    name                 = "storage-${each.key}"
    private_dns_zone_ids = [each.value.id]
  }
}
