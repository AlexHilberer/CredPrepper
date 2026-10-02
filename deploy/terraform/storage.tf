resource "azurerm_storage_account" "main" {
  name                            = local.storage_name
  resource_group_name             = azurerm_resource_group.main.name
  location                        = azurerm_resource_group.main.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  tags                            = local.tags
}

resource "azurerm_storage_table" "tables" {
  for_each             = toset(["providers", "exams", "panels", "questions", "users", "exports"])
  name                 = each.key
  storage_account_name = azurerm_storage_account.main.name
}

resource "azurerm_storage_container" "containers" {
  for_each              = toset(["media", "uploads", "exports"])
  name                  = each.key
  storage_account_id    = azurerm_storage_account.main.id
  container_access_type = "private"
}

resource "azurerm_storage_queue" "export_requests" {
  name                 = "export-requests"
  storage_account_name = azurerm_storage_account.main.name
}

resource "azurerm_storage_container" "function_packages" {
  name                  = "function-packages"
  storage_account_id    = azurerm_storage_account.main.id
  container_access_type = "private"
}

locals {
  # Who may do what with the data: the site reads and writes everything and queues exports; the PDF jobs store results.
  storage_roles = {
    web_tables  = { role = "Storage Table Data Contributor", principal = azurerm_linux_web_app.web.identity[0].principal_id }
    web_blobs   = { role = "Storage Blob Data Contributor", principal = azurerm_linux_web_app.web.identity[0].principal_id }
    web_queue   = { role = "Storage Queue Data Message Sender", principal = azurerm_linux_web_app.web.identity[0].principal_id }
    jobs_tables = { role = "Storage Table Data Contributor", principal = azurerm_user_assigned_identity.jobs.principal_id }
    jobs_blobs  = { role = "Storage Blob Data Contributor", principal = azurerm_user_assigned_identity.jobs.principal_id }
    jobs_queue  = { role = "Storage Queue Data Message Processor", principal = azurerm_user_assigned_identity.jobs.principal_id }
  }
}

resource "azurerm_role_assignment" "storage" {
  for_each             = local.storage_roles
  scope                = azurerm_storage_account.main.id
  role_definition_name = each.value.role
  principal_id         = each.value.principal
}
