resource "azurerm_service_plan" "main" {
  name                = "plan-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = var.app_service_sku
  tags                = local.tags
}

locals {
  vault_reference = { for name, secret in azurerm_key_vault_secret.secrets : name => "@Microsoft.KeyVault(SecretUri=${secret.versionless_id})" }
  always_on       = var.app_service_sku != "F1"
}

# The site: the built frontend and the API in one container, one origin, with App Service's URL and managed certificate.
resource "azurerm_linux_web_app" "web" {
  name                = local.web_app_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  service_plan_id     = azurerm_service_plan.main.id
  https_only          = true
  tags                = local.tags

  identity {
    type = "SystemAssigned"
  }

  site_config {
    always_on                               = local.always_on
    ftps_state                              = "Disabled"
    container_registry_use_managed_identity = true

    application_stack {
      docker_registry_url = "https://${azurerm_container_registry.main.login_server}"
      docker_image_name   = "certprepper-web:${var.image_tag}"
    }
  }

  app_settings = {
    WEBSITES_PORT                       = "8000"
    WEBSITES_CONTAINER_START_TIME_LIMIT = "600"
    WEBSITES_ENABLE_APP_SERVICE_STORAGE = "false"
    DEBUG                               = "0"
    ALLOWED_HOSTS                       = "${local.web_app_name}.azurewebsites.net"
    PUBLIC_URL                          = local.web_url
    STORAGE_ACCOUNT_NAME                = azurerm_storage_account.main.name
    AUTH_MODE                           = "entra"
    ENTRA_TENANT_ID                     = var.entra_tenant_id
    ENTRA_BACKEND_CLIENT_ID             = var.entra_client_id
    ENTRA_ADMIN_EMAILS                  = join(",", var.entra_admin_emails)
    DJANGO_SECRET_KEY                   = local.vault_reference["django-secret-key"]
    ENTRA_BACKEND_CLIENT_SECRET         = local.vault_reference["entra-client-secret"]
    EXPORT_SERVICE_TOKEN                = local.vault_reference["export-service-token"]
  }
}

# PDF jobs run on Container Apps: they scale to zero and the free monthly grant covers them.
resource "azurerm_user_assigned_identity" "jobs" {
  name                = "id-certprepper-jobs-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_container_app_environment" "main" {
  name                = "cae-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_container_app_environment" "private" {
  name                     = "cae-certprepper-private-${local.suffix}"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  infrastructure_subnet_id = azurerm_subnet.jobs.id
  tags                     = local.tags
}

locals {
  job_secrets = {
    "export-service-token" = "export-service-token"
    "queue-connection"     = "queue-connection"
  }
  job_environment = {
    BACKEND_URL          = local.web_url
    STORAGE_ACCOUNT_NAME = azurerm_storage_account.main.name
    AZURE_CLIENT_ID      = azurerm_user_assigned_identity.jobs.client_id
  }
}

# Builds one requested PDF per execution; a queue message starts an execution within about half a minute.
resource "azurerm_container_app_job" "worker" {
  name                         = "job-certprepper-pdf-${local.suffix}"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  container_app_environment_id = azurerm_container_app_environment.main.id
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

  dynamic "secret" {
    for_each = local.job_secrets
    content {
      name                = secret.key
      identity            = azurerm_user_assigned_identity.jobs.id
      key_vault_secret_id = azurerm_key_vault_secret.secrets[secret.value].versionless_id
    }
  }

  event_trigger_config {
    parallelism              = 1
    replica_completion_count = 1

    scale {
      min_executions              = 0
      max_executions              = 2
      polling_interval_in_seconds = 30

      rules {
        name             = "export-queue"
        custom_rule_type = "azure-queue"
        metadata = {
          queueName   = azurerm_storage_queue.export_requests.name
          queueLength = "1"
        }
        authentication {
          secret_name       = "queue-connection"
          trigger_parameter = "connection"
        }
      }
    }
  }

  template {
    container {
      name    = "worker"
      image   = "${azurerm_container_registry.main.login_server}/certprepper-exporter:${var.image_tag}"
      command = ["python", "-m", "app.worker", "--once"]
      cpu     = 1
      memory  = "2Gi"

      dynamic "env" {
        for_each = local.job_environment
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name        = "EXPORT_SERVICE_TOKEN"
        secret_name = "export-service-token"
      }
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets, azurerm_role_assignment.storage]
}

# Every night: queue a rebuild of the standard PDFs of exams that changed.
resource "azurerm_container_app_job" "nightly" {
  name                         = "job-certprepper-nightly-${local.suffix}"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  container_app_environment_id = azurerm_container_app_environment.main.id
  replica_timeout_in_seconds   = 900
  replica_retry_limit          = 1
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
    cron_expression          = "0 2 * * *"
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name    = "nightly"
      image   = "${azurerm_container_registry.main.login_server}/certprepper-exporter:${var.image_tag}"
      command = ["python", "-m", "app.nightly"]
      cpu     = 0.25
      memory  = "0.5Gi"

      env {
        name  = "BACKEND_URL"
        value = local.web_url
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
  container_app_environment_id = azurerm_container_app_environment.private.id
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
    }
  }

  depends_on = [azurerm_role_assignment.jobs_pull, azurerm_role_assignment.jobs_secrets, azurerm_role_assignment.storage, azurerm_private_endpoint.storage]
}
