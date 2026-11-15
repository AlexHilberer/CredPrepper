# Optional separate account for the backups (var.create_backup_account), so they survive damage to the main account and are replicated to a second region.
resource "azurerm_storage_account" "backup" {
  count                           = var.create_backup_account ? 1 : 0
  name                            = "certprepperbk${local.suffix}"
  resource_group_name             = azurerm_resource_group.main.name
  location                        = azurerm_resource_group.main.location
  account_tier                    = "Standard"
  account_replication_type        = var.backup_account_replication
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  default_to_oauth_authentication = true

  blob_properties {
    versioning_enabled = true
    delete_retention_policy {
      days = 30
    }
    container_delete_retention_policy {
      days = 30
    }
  }
  tags = local.tags

  lifecycle {
    precondition {
      condition     = var.backup_storage_account_id == ""
      error_message = "Set either create_backup_account or backup_storage_account_id, not both."
    }
  }
}

resource "azurerm_storage_container" "backup" {
  count                 = var.create_backup_account ? 1 : 0
  name                  = "backups"
  storage_account_id    = azurerm_storage_account.backup[0].id
  container_access_type = "private"
}

# The jobs identity writes through backup_remote (backup.tf); the deployer reads, so the developer login can verify a backup.
resource "azurerm_role_assignment" "backup_deployer_read" {
  count                = var.create_backup_account ? 1 : 0
  scope                = azurerm_storage_account.backup[0].id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = data.azurerm_client_config.current.object_id
}

resource "azurerm_storage_management_policy" "backup" {
  count              = var.create_backup_account ? 1 : 0
  storage_account_id = azurerm_storage_account.backup[0].id

  rule {
    name    = "age-backups"
    enabled = true
    filters {
      prefix_match = ["backups/certprepper-"]
      blob_types   = ["blockBlob"]
    }
    actions {
      base_blob {
        tier_to_cool_after_days_since_modification_greater_than    = var.backup_cool_after_days > 0 ? var.backup_cool_after_days : null
        tier_to_archive_after_days_since_modification_greater_than = var.backup_archive_after_days > 0 ? var.backup_archive_after_days : null
        delete_after_days_since_modification_greater_than          = var.backup_delete_after_days > 0 ? var.backup_delete_after_days : null
      }
    }
  }
}
