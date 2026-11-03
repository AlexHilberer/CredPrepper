# Background work runs on Container Apps jobs: they scale to zero and the free monthly grant covers them.
resource "azurerm_user_assigned_identity" "jobs" {
  name                = "id-certprepper-jobs-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_container_app_environment" "jobs" {
  name                = "cae-certprepper-jobs-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

locals {
  site_url = "https://${azurerm_static_web_app.main.default_host_name}"
  job_environment = {
    BACKEND_URL          = local.site_url
    STORAGE_ACCOUNT_NAME = azurerm_storage_account.main.name
    AZURE_CLIENT_ID      = azurerm_user_assigned_identity.jobs.client_id
  }
}

# Builds one requested PDF per execution. The queue scale rule authenticates with the jobs' identity (azurerm cannot express that), so this job is defined through azapi.
resource "azapi_resource" "worker" {
  type                      = "Microsoft.App/jobs@2025-01-01"
  name                      = "job-certprepper-pdf-${local.suffix}"
  parent_id                 = azurerm_resource_group.main.id
  location                  = azurerm_resource_group.main.location
  tags                      = local.tags
  schema_validation_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.jobs.id]
  }

  body = {
    properties = {
      environmentId = azurerm_container_app_environment.jobs.id
      configuration = {
        triggerType       = "Event"
        replicaTimeout    = 3600
        replicaRetryLimit = 0
        eventTriggerConfig = {
          parallelism            = 1
          replicaCompletionCount = 1
          scale = {
            minExecutions   = 0
            maxExecutions   = 2
            pollingInterval = 30
            rules = [{
              name     = "export-queue"
              type     = "azure-queue"
              identity = azurerm_user_assigned_identity.jobs.id
              metadata = {
                accountName = azurerm_storage_account.main.name
                queueName   = azapi_resource.export_requests.name
                queueLength = "1"
              }
            }]
          }
        }
        registries = [{ server = azurerm_container_registry.main.login_server, identity = azurerm_user_assigned_identity.jobs.id }]
        secrets    = [{ name = "export-service-token", identity = azurerm_user_assigned_identity.jobs.id, keyVaultUrl = azurerm_key_vault_secret.secrets["export-service-token"].versionless_id }]
      }
      template = {
        containers = [{
          name      = "worker"
          image     = "${azurerm_container_registry.main.login_server}/certprepper-exporter:${var.image_tag}"
          command   = ["python", "-m", "app.worker", "--once"]
          resources = { cpu = 1, memory = "2Gi" }
          env = concat(
            [for name, value in local.job_environment : { name = name, value = value }],
            [{ name = "EXPORT_SERVICE_TOKEN", secretRef = "export-service-token" }],
          )
        }]
      }
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets, azurerm_role_assignment.storage]
}

# Reads one uploaded import per execution (PDF through the model, or JSON/ZIP) and stages the questions for review.
resource "azapi_resource" "extractor" {
  type                      = "Microsoft.App/jobs@2025-01-01"
  name                      = "job-certprepper-extract-${local.suffix}"
  parent_id                 = azurerm_resource_group.main.id
  location                  = azurerm_resource_group.main.location
  tags                      = local.tags
  schema_validation_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.jobs.id]
  }

  body = {
    properties = {
      environmentId = azurerm_container_app_environment.jobs.id
      configuration = {
        triggerType       = "Event"
        replicaTimeout    = 7200
        replicaRetryLimit = 0
        eventTriggerConfig = {
          parallelism            = 1
          replicaCompletionCount = 1
          scale = {
            minExecutions   = 0
            maxExecutions   = 3
            pollingInterval = 30
            rules = [{
              name     = "import-queue"
              type     = "azure-queue"
              identity = azurerm_user_assigned_identity.jobs.id
              metadata = {
                accountName = azurerm_storage_account.main.name
                queueName   = azapi_resource.import_requests.name
                queueLength = "1"
              }
            }]
          }
        }
        registries = [{ server = azurerm_container_registry.main.login_server, identity = azurerm_user_assigned_identity.jobs.id }]
        secrets = [
          { name = "django-secret-key", identity = azurerm_user_assigned_identity.jobs.id, keyVaultUrl = azurerm_key_vault_secret.secrets["django-secret-key"].versionless_id },
          { name = "foundry-api-key", identity = azurerm_user_assigned_identity.jobs.id, keyVaultUrl = azurerm_key_vault_secret.secrets["foundry-api-key"].versionless_id },
        ]
      }
      template = {
        containers = [{
          name      = "extractor"
          image     = "${azurerm_container_registry.main.login_server}/certprepper-extractor:${var.image_tag}"
          resources = { cpu = 2, memory = "4Gi" }
          env = concat(
            [for name, value in local.job_environment : { name = name, value = value }],
            [
              { name = "DJANGO_SECRET_KEY", secretRef = "django-secret-key" },
              { name = "FOUNDRY_API_KEY", secretRef = "foundry-api-key" },
              { name = "FOUNDRY_ENDPOINT", value = azurerm_cognitive_account.foundry.endpoint },
              { name = "FOUNDRY_EMBEDDINGS_DEPLOYMENT", value = azurerm_cognitive_deployment.embeddings.name },
              { name = "FOUNDRY_CHAT_DEPLOYMENT", value = azurerm_cognitive_deployment.chat.name },
            ],
          )
        }]
      }
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets, azurerm_role_assignment.storage]
}

# Every Sunday: queue a rebuild of every PDF.
resource "azurerm_container_app_job" "weekly" {
  name                         = "job-certprepper-weekly-${local.suffix}"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  container_app_environment_id = azurerm_container_app_environment.jobs.id
  replica_timeout_in_seconds   = 3600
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
    name                = "export-service-token"
    identity            = azurerm_user_assigned_identity.jobs.id
    key_vault_secret_id = azurerm_key_vault_secret.secrets["export-service-token"].versionless_id
  }

  schedule_trigger_config {
    cron_expression          = "0 2 * * 0"
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name    = "weekly"
      image   = "${azurerm_container_registry.main.login_server}/certprepper-exporter:${var.image_tag}"
      command = ["python", "-m", "app.weekly"]
      cpu     = 0.25
      memory  = "0.5Gi"

      env {
        name  = "BACKEND_URL"
        value = local.site_url
      }
      env {
        name        = "EXPORT_SERVICE_TOKEN"
        secret_name = "export-service-token"
      }
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets]
}

resource "azurerm_container_app_job" "importer" {
  name                         = "job-certprepper-import-${local.suffix}"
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

  secret {
    name                = "foundry-api-key"
    identity            = azurerm_user_assigned_identity.jobs.id
    key_vault_secret_id = azurerm_key_vault_secret.secrets["foundry-api-key"].versionless_id
  }

  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name   = "importer"
      image  = "${azurerm_container_registry.main.login_server}/certprepper-importer:import"
      cpu    = 1
      memory = "2Gi"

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
      env {
        name        = "FOUNDRY_API_KEY"
        secret_name = "foundry-api-key"
      }
      env {
        name  = "FOUNDRY_ENDPOINT"
        value = azurerm_cognitive_account.foundry.endpoint
      }
      env {
        name  = "FOUNDRY_EMBEDDINGS_DEPLOYMENT"
        value = azurerm_cognitive_deployment.embeddings.name
      }
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets, azurerm_role_assignment.storage]
}
