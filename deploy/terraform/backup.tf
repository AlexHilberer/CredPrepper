# Backups: a weekly job writes every table and image to the backups container, here or in another storage account;
# `deploy.sh backup` and `deploy.sh restore` run the same commands by hand (see backend/exams/backup/README.md).
locals {
  backup_account = var.backup_storage_account_id == "" ? "" : element(split("/", var.backup_storage_account_id), length(split("/", var.backup_storage_account_id)) - 1)
}

# The jobs identity may write to the other account (the account of this deployment is covered by its storage roles).
resource "azurerm_role_assignment" "backup_remote" {
  count                = var.backup_storage_account_id == "" ? 0 : 1
  scope                = var.backup_storage_account_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.jobs.principal_id
}

resource "azurerm_container_app_job" "backup" {
  count                        = var.scheduled_jobs ? 1 : 0
  name                         = "job-certprepper-backup-${local.suffix}"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  container_app_environment_id = azurerm_container_app_environment.jobs.id
  replica_timeout_in_seconds   = 7200
  replica_retry_limit          = 0
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.jobs.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.jobs.id
  }

  secret {
    name                = "django-secret-key"
    identity            = azurerm_user_assigned_identity.jobs.id
    key_vault_secret_id = azurerm_key_vault_secret.secrets["django-secret-key"].versionless_id
  }

  schedule_trigger_config {
    cron_expression          = var.backup_schedule
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name    = "backup"
      image   = "${azurerm_container_registry.main.login_server}/certprepper-importer:import"
      command = ["python", "manage.py", "backup_data"]
      cpu     = 0.5
      memory  = "1Gi"

      env {
        name  = "STORAGE_ACCOUNT_NAME"
        value = azurerm_storage_account.main.name
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.jobs.client_id
      }
      env {
        name        = "DJANGO_SECRET_KEY"
        secret_name = "django-secret-key"
      }
      dynamic "env" {
        for_each = local.sql_environment
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = local.backup_account == "" ? [] : [local.backup_account]
        content {
          name  = "BACKUP_STORAGE_ACCOUNT_NAME"
          value = env.value
        }
      }
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets, azurerm_role_assignment.storage, azurerm_role_assignment.backup_remote]
}
