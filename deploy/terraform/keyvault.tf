resource "azurerm_key_vault" "main" {
  name                       = local.key_vault_name
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  soft_delete_retention_days = 7
  purge_protection_enabled   = false
  tags                       = local.tags
}

resource "azurerm_role_assignment" "deployer_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

resource "azurerm_role_assignment" "web_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_linux_web_app.web.identity[0].principal_id
}

resource "azurerm_role_assignment" "jobs_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.jobs.principal_id
}

resource "random_password" "export_service_token" {
  length  = 48
  special = false
}

locals {
  secrets = {
    "django-secret-key"    = random_password.django_secret_key.result
    "entra-client-secret"  = var.entra_client_secret
    "export-service-token" = random_password.export_service_token.result
    "queue-connection"     = azurerm_storage_account.main.primary_connection_string
  }
}

resource "azurerm_key_vault_secret" "secrets" {
  for_each     = nonsensitive(toset(keys(local.secrets)))
  name         = each.key
  value        = local.secrets[each.key]
  key_vault_id = azurerm_key_vault.main.id
  depends_on   = [azurerm_role_assignment.deployer_secrets]
}

# These two were separate resources before the secrets became one set.
moved {
  from = azurerm_key_vault_secret.django_secret_key
  to   = azurerm_key_vault_secret.secrets["django-secret-key"]
}

moved {
  from = azurerm_key_vault_secret.entra_client_secret
  to   = azurerm_key_vault_secret.secrets["entra-client-secret"]
}
