resource "azurerm_static_web_app" "main" {
  name                = "swa-certprepper-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku_tier            = "Standard"
  sku_size            = "Standard"
  tags                = local.tags
}

resource "azurerm_service_plan" "functions" {
  name                = "plan-certprepper-functions-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = "FC1"
  tags                = local.tags
}

resource "azurerm_user_assigned_identity" "api" {
  name                = "id-certprepper-api-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_role_assignment" "api_storage" {
  for_each = toset([
    "Storage Blob Data Owner",
    "Storage Queue Data Contributor",
    "Storage Table Data Contributor",
  ])
  scope                = azurerm_storage_account.main.id
  role_definition_name = each.key
  principal_id         = azurerm_user_assigned_identity.api.principal_id
}

resource "azurerm_role_assignment" "api_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_function_app_flex_consumption.api.identity[0].principal_id
}

resource "azurerm_function_app_flex_consumption" "api" {
  name                              = "func-certprepper-${local.suffix}"
  resource_group_name               = azurerm_resource_group.main.name
  location                          = azurerm_resource_group.main.location
  service_plan_id                   = azurerm_service_plan.functions.id
  storage_container_type            = "blobContainer"
  storage_container_endpoint        = "${azurerm_storage_account.main.primary_blob_endpoint}${azurerm_storage_container.function_packages.name}"
  storage_authentication_type       = "UserAssignedIdentity"
  storage_user_assigned_identity_id = azurerm_user_assigned_identity.api.id
  runtime_name                      = "python"
  runtime_version                   = "3.11"
  virtual_network_subnet_id         = azurerm_subnet.functions.id
  https_only                        = true
  tags                              = local.tags

  identity {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.api.id]
  }

  site_config {
    minimum_tls_version    = "1.2"
    vnet_route_all_enabled = true
  }

  app_settings = {
    DEBUG                            = "0"
    ALLOWED_HOSTS                    = "${azurerm_static_web_app.main.default_host_name},func-certprepper-${local.suffix}.azurewebsites.net"
    PUBLIC_URL                       = "https://${azurerm_static_web_app.main.default_host_name}"
    STORAGE_ACCOUNT_NAME             = azurerm_storage_account.main.name
    AZURE_CLIENT_ID                  = azurerm_user_assigned_identity.api.client_id
    AzureWebJobsStorage__accountName = azurerm_storage_account.main.name
    AzureWebJobsStorage__credential  = "managedidentity"
    AzureWebJobsStorage__clientId    = azurerm_user_assigned_identity.api.client_id
    AUTH_MODE                        = "entra"
    ENTRA_TENANT_ID                  = var.entra_tenant_id
    ENTRA_BACKEND_CLIENT_ID          = var.entra_client_id
    ENTRA_ADMIN_EMAILS               = join(",", var.entra_admin_emails)
    DJANGO_SECRET_KEY                = local.vault_reference["django-secret-key"]
    ENTRA_BACKEND_CLIENT_SECRET      = local.vault_reference["entra-client-secret"]
    EXPORT_SERVICE_TOKEN             = local.vault_reference["export-service-token"]
  }

  depends_on = [azurerm_role_assignment.api_storage, azurerm_private_endpoint.storage]

  lifecycle {
    ignore_changes = [auth_settings_v2]
  }
}

resource "azurerm_static_web_app_function_app_registration" "api" {
  static_web_app_id = azurerm_static_web_app.main.id
  function_app_id   = azurerm_function_app_flex_consumption.api.id
}
