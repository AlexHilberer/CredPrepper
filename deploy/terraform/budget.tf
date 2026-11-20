# Weekly job (var.budget_resume_enabled) that queues the imports again which failed because the monthly model cost control was used up; it needs storage access only.
resource "azurerm_container_app_job" "budget_resume" {
  count                        = var.budget_resume_enabled ? 1 : 0
  name                         = "job-certprepper-resume-${local.suffix}"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  container_app_environment_id = azurerm_container_app_environment.jobs.id
  replica_timeout_in_seconds   = 600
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
    cron_expression          = "0 4 * * 1"
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name    = "resume"
      image   = "${azurerm_container_registry.main.login_server}/certprepper-importer:import"
      command = ["python", "manage.py", "resume_budget_jobs"]
      cpu     = 0.25
      memory  = "0.5Gi"

      dynamic "env" {
        for_each = local.manage_env
        content {
          name        = env.value.name
          value       = try(env.value.value, null)
          secret_name = try(env.value.secret_name, null)
        }
      }
    }
  }

  depends_on = [azurerm_role_assignment.grants, azurerm_role_assignment.storage]
}
