# The assistant connector (MCP server): scales to zero, signs people in with Entra and reads or writes only what practice needs.
resource "azurerm_user_assigned_identity" "mcp" {
  name                = "id-certprepper-mcp-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

locals {
  mcp_url = "https://app-certprepper-mcp-${local.suffix}.${azurerm_container_app_environment.jobs.default_domain}"
  mcp_roles = {
    tables = { role = "Storage Table Data Contributor", scope = azurerm_storage_account.main.id }
    media  = { role = "Storage Blob Data Reader", scope = azurerm_storage_container.containers["media"].id }
    adding = { role = "Storage Blob Data Reader", scope = azurerm_storage_container.containers["uploads"].id }
    secret = { role = "Key Vault Secrets User", scope = azurerm_key_vault.main.id }
    pull   = { role = "AcrPull", scope = azurerm_container_registry.main.id }
  }
}

resource "azurerm_role_assignment" "mcp" {
  for_each             = local.mcp_roles
  scope                = each.value.scope
  role_definition_name = each.value.role
  principal_id         = azurerm_user_assigned_identity.mcp.principal_id
}

resource "azapi_resource" "mcp" {
  type                      = "Microsoft.App/containerApps@2025-01-01"
  name                      = "app-certprepper-mcp-${local.suffix}"
  parent_id                 = azurerm_resource_group.main.id
  location                  = azurerm_resource_group.main.location
  tags                      = local.tags
  schema_validation_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.mcp.id]
  }

  body = {
    properties = {
      environmentId = azurerm_container_app_environment.jobs.id
      configuration = {
        ingress    = { external = true, targetPort = 8001, transport = "auto" }
        registries = [{ server = azurerm_container_registry.main.login_server, identity = azurerm_user_assigned_identity.mcp.id }]
        secrets = [
          { name = "django-secret-key", identity = azurerm_user_assigned_identity.mcp.id, keyVaultUrl = azurerm_key_vault_secret.secrets["django-secret-key"].versionless_id },
          { name = "entra-client-secret", identity = azurerm_user_assigned_identity.mcp.id, keyVaultUrl = azurerm_key_vault_secret.secrets["entra-client-secret"].versionless_id },
        ]
      }
      template = {
        containers = [{
          name      = "mcp"
          image     = "${azurerm_container_registry.main.login_server}/certprepper-mcp:${var.image_tag}"
          resources = { cpu = 0.5, memory = "1Gi" }
          env = concat([
            { name = "MCP_PUBLIC_URL", value = local.mcp_url },
            { name = "MCP_IDENTITY", value = "entra" },
            { name = "AUTH_MODE", value = "swa" },
            { name = "PUBLIC_URL", value = local.site_url },
            { name = "STORAGE_ACCOUNT_NAME", value = azurerm_storage_account.main.name },
            { name = "AZURE_CLIENT_ID", value = azurerm_user_assigned_identity.mcp.client_id },
            { name = "DJANGO_SECRET_KEY", secretRef = "django-secret-key" },
            { name = "ENTRA_TENANT_ID", value = coalesce(var.entra_tenant_id, data.azurerm_client_config.current.tenant_id) },
            { name = "ENTRA_BACKEND_CLIENT_ID", value = var.entra_client_id },
            { name = "ENTRA_BACKEND_CLIENT_SECRET", secretRef = "entra-client-secret" },
          ], [for name, value in local.sql_environment : { name = name, value = value }])
        }]
        scale = { minReplicas = 0, maxReplicas = 3 }
      }
    }
  }

  depends_on = [azurerm_role_assignment.mcp, azurerm_role_assignment.storage]
}

resource "terraform_data" "entra_mcp_sign_in" {
  triggers_replace = [local.mcp_url]

  input = {
    client_id = var.entra_client_id
    uri       = "${local.mcp_url}/oauth/callback"
  }

  provisioner "local-exec" {
    command = "${path.module}/../scripts/entra_redirect.sh add ${self.input.client_id} ${self.input.uri}"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "${path.module}/../scripts/entra_redirect.sh remove ${self.input.client_id} ${self.input.uri}"
  }
}
