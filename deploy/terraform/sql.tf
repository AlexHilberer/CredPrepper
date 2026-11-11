# Azure SQL holds the catalog, questions, users, flags, attempts and export records (STORE_BACKEND=sql); progress, imports, MCP secrets and embeddings stay on the storage account.
locals {
  sql_enabled = var.store_backend == "sql"
  sql_environment = local.sql_enabled ? {
    STORE_BACKEND = "sql"
    SQL_HOST      = one(azurerm_mssql_server.main[*].fully_qualified_domain_name)
    SQL_DATABASE  = one(azurerm_mssql_database.main[*].name)
    SQL_AUTH      = "msi"
  } : { STORE_BACKEND = "table" }
}

# The Entra admin is a group: the jobs identity (it creates database users and runs migrations) and the people who deployed.
resource "azuread_group" "sql_admins" {
  count            = local.sql_enabled ? 1 : 0
  display_name     = "certprepper-sql-admins-${local.suffix}"
  security_enabled = true
}

resource "azuread_group_member" "sql_admin_jobs" {
  count            = local.sql_enabled ? 1 : 0
  group_object_id  = azuread_group.sql_admins[0].object_id
  member_object_id = azurerm_user_assigned_identity.jobs.principal_id
}

resource "azuread_group_member" "sql_admin_deployer" {
  count            = local.sql_enabled ? 1 : 0
  group_object_id  = azuread_group.sql_admins[0].object_id
  member_object_id = data.azurerm_client_config.current.object_id
}

resource "azurerm_mssql_server" "main" {
  count               = local.sql_enabled ? 1 : 0
  name                = "sql-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.sql_location
  version             = "12.0"
  minimum_tls_version = "1.2"
  tags                = local.tags

  azuread_administrator {
    login_username              = azuread_group.sql_admins[0].display_name
    object_id                   = azuread_group.sql_admins[0].object_id
    azuread_authentication_only = true
  }
}

resource "azurerm_mssql_database" "main" {
  count                       = local.sql_enabled ? 1 : 0
  name                        = "certprepper"
  server_id                   = azurerm_mssql_server.main[0].id
  sku_name                    = "GP_S_Gen5_1"
  min_capacity                = 0.5
  max_size_gb                 = 32
  auto_pause_delay_in_minutes = var.sql_auto_pause_minutes
  storage_account_type        = "Local"
  tags                        = local.tags
}

# Accepted limit of the no-VNet design (see docs/plans): every Azure service may reach the server, only Entra identities with a database user can sign in.
resource "azurerm_mssql_firewall_rule" "azure_services" {
  count            = local.sql_enabled ? 1 : 0
  name             = "AllowAzureServices"
  server_id        = azurerm_mssql_server.main[0].id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}
