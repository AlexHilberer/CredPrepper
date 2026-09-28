# One identity per app, created first so its roles exist before the apps pull images or read secrets.
resource "azurerm_user_assigned_identity" "web" {
  name                = "id-certprepper-web-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_user_assigned_identity" "exporter" {
  name                = "id-certprepper-pdf-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

# Consumption environment: apps scale to zero and the monthly free grant covers normal use.
resource "azurerm_container_app_environment" "main" {
  name                = "cae-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_container_app" "web" {
  name                         = local.web_app_name
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.web.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.web.id
  }

  secret {
    name                = "django-secret-key"
    identity            = azurerm_user_assigned_identity.web.id
    key_vault_secret_id = azurerm_key_vault_secret.django_secret_key.versionless_id
  }

  secret {
    name                = "entra-client-secret"
    identity            = azurerm_user_assigned_identity.web.id
    key_vault_secret_id = azurerm_key_vault_secret.entra_client_secret.versionless_id
  }

  ingress {
    external_enabled = true
    target_port      = 8000
    transport        = "auto"

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 2

    container {
      name   = "web"
      image  = "${azurerm_container_registry.main.login_server}/certprepper-web:${var.image_tag}"
      cpu    = 0.5
      memory = "1Gi"

      env {
        name  = "DEBUG"
        value = "0"
      }
      env {
        name  = "ALLOWED_HOSTS"
        value = "${local.web_app_name}.${local.env_domain}"
      }
      env {
        name  = "PUBLIC_URL"
        value = local.web_url
      }
      env {
        name  = "STORAGE_ACCOUNT_NAME"
        value = azurerm_storage_account.main.name
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.web.client_id
      }
      env {
        name  = "AUTH_MODE"
        value = "entra"
      }
      env {
        name  = "ENTRA_TENANT_ID"
        value = var.entra_tenant_id
      }
      env {
        name  = "ENTRA_BACKEND_CLIENT_ID"
        value = var.entra_client_id
      }
      env {
        name  = "ENTRA_ADMIN_EMAILS"
        value = join(",", var.entra_admin_emails)
      }
      env {
        name  = "EXPORTER_URL"
        value = local.exporter_url
      }
      env {
        name        = "DJANGO_SECRET_KEY"
        secret_name = "django-secret-key"
      }
      env {
        name        = "ENTRA_BACKEND_CLIENT_SECRET"
        secret_name = "entra-client-secret"
      }
    }
  }

  depends_on = [
    azurerm_role_assignment.web_pull,
    azurerm_role_assignment.web_secrets,
    azurerm_role_assignment.web_tables,
    azurerm_role_assignment.web_blobs,
  ]
}

# Only reachable from inside the environment: the site forwards /export to it.
resource "azurerm_container_app" "exporter" {
  name                         = local.exporter_app_name
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.exporter.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.exporter.id
  }

  ingress {
    external_enabled = false
    target_port      = 8001
    transport        = "auto"

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1

    container {
      name   = "exporter"
      image  = "${azurerm_container_registry.main.login_server}/certprepper-exporter:${var.image_tag}"
      cpu    = 1
      memory = "2Gi"

      env {
        name  = "BACKEND_URL"
        value = local.web_url
      }
    }
  }

  depends_on = [azurerm_role_assignment.exporter_pull]
}
