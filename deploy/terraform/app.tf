resource "azurerm_service_plan" "main" {
  name                = "plan-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = var.app_service_sku
  tags                = local.tags
}

locals {
  vault_reference = { for name, secret in {
    django_secret_key   = azurerm_key_vault_secret.django_secret_key
    entra_client_secret = azurerm_key_vault_secret.entra_client_secret
  } : name => "@Microsoft.KeyVault(SecretUri=${secret.versionless_id})" }
}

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
    always_on                               = true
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
    EXPORTER_URL                        = local.exporter_url
    DJANGO_SECRET_KEY                   = local.vault_reference["django_secret_key"]
    ENTRA_BACKEND_CLIENT_SECRET         = local.vault_reference["entra_client_secret"]
  }
}

resource "azurerm_linux_web_app" "exporter" {
  name                = local.exporter_app_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  service_plan_id     = azurerm_service_plan.main.id
  https_only          = true
  tags                = local.tags

  identity {
    type = "SystemAssigned"
  }

  site_config {
    always_on                               = true
    ftps_state                              = "Disabled"
    container_registry_use_managed_identity = true
    application_stack {
      docker_registry_url = "https://${azurerm_container_registry.main.login_server}"
      docker_image_name   = "certprepper-exporter:${var.image_tag}"
    }
  }

  app_settings = {
    WEBSITES_PORT                       = "8001"
    WEBSITES_CONTAINER_START_TIME_LIMIT = "600"
    WEBSITES_ENABLE_APP_SERVICE_STORAGE = "false"
    BACKEND_URL                         = local.web_url
  }
}
