data "azurerm_client_config" "current" {}

resource "random_string" "suffix" {
  length  = 5
  upper   = false
  special = false
}

resource "random_password" "django_secret_key" {
  length  = 64
  special = false
}

locals {
  suffix            = random_string.suffix.result
  storage_name      = "certprepper${local.suffix}"
  registry_name     = "certprepper${local.suffix}"
  key_vault_name    = "kv-certprepper-${local.suffix}"
  web_app_name      = "ca-certprepper-web-${local.suffix}"
  exporter_app_name = "ca-certprepper-pdf-${local.suffix}"
  env_domain        = azurerm_container_app_environment.main.default_domain
  web_url           = "https://${local.web_app_name}.${local.env_domain}"
  exporter_url      = "https://${local.exporter_app_name}.internal.${local.env_domain}"
  tags              = { project = "certprepper" }
}

resource "azurerm_resource_group" "main" {
  name     = var.resource_group_name
  location = var.location
  tags     = local.tags
}
