# The extractor reads untrusted PDFs, so it has its own identity: only the import and upload blobs, the import queue, the tables, the Foundry key and image pulls.
resource "azurerm_user_assigned_identity" "extractor" {
  name                = "id-certprepper-extract-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

locals {
  extractor_roles = {
    blobs  = { role = "Storage Blob Data Contributor", scope = azurerm_storage_container.containers["imports"].id }
    adding = { role = "Storage Blob Data Contributor", scope = azurerm_storage_container.containers["uploads"].id }
    queue  = { role = "Storage Queue Data Contributor", scope = "${azurerm_storage_account.main.id}/queueServices/default/queues/${azapi_resource.import_requests.name}" }
    tables = { role = "Storage Table Data Contributor", scope = azurerm_storage_account.main.id }
    secret = { role = "Key Vault Secrets User", scope = azurerm_key_vault_secret.secrets["foundry-api-key"].resource_versionless_id }
    pull   = { role = "AcrPull", scope = azurerm_container_registry.main.id }
  }
}

resource "azurerm_role_assignment" "extractor" {
  for_each             = local.extractor_roles
  scope                = each.value.scope
  role_definition_name = each.value.role
  principal_id         = azurerm_user_assigned_identity.extractor.principal_id
}

moved {
  from = azapi_resource.extractor
  to   = azapi_resource.extractor[0]
}

# Reads one uploaded import per execution (PDF through the model, or JSON/ZIP) and stages the questions for review.
resource "azapi_resource" "extractor" {
  count                     = var.import_runner == "extractor" ? 1 : 0
  type                      = "Microsoft.App/jobs@2025-01-01"
  name                      = "job-certprepper-extract-${local.suffix}"
  parent_id                 = azurerm_resource_group.main.id
  location                  = azurerm_resource_group.main.location
  tags                      = local.tags
  schema_validation_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.extractor.id]
  }

  body = {
    properties = {
      environmentId = azurerm_container_app_environment.jobs.id
      configuration = {
        triggerType       = "Event"
        replicaTimeout    = 21600
        replicaRetryLimit = 0
        eventTriggerConfig = {
          parallelism            = 1
          replicaCompletionCount = 1
          scale = {
            minExecutions   = 0
            maxExecutions   = var.import_workers
            pollingInterval = 30
            rules = [{
              name     = "import-queue"
              type     = "azure-queue"
              identity = azurerm_user_assigned_identity.extractor.id
              metadata = {
                accountName = azurerm_storage_account.main.name
                queueName   = azapi_resource.import_requests.name
                queueLength = "1"
              }
            }]
          }
        }
        registries = [{ server = azurerm_container_registry.main.login_server, identity = azurerm_user_assigned_identity.extractor.id }]
        secrets = [
          { name = "foundry-api-key", identity = azurerm_user_assigned_identity.extractor.id, keyVaultUrl = azurerm_key_vault_secret.secrets["foundry-api-key"].versionless_id },
        ]
      }
      template = {
        containers = [{
          name      = "extractor"
          image     = "${azurerm_container_registry.main.login_server}/certprepper-extractor:${var.image_tag}"
          resources = { cpu = 2, memory = "4Gi" }
          env = concat(
            [
              { name = "BACKEND_URL", value = local.site_url },
              { name = "STORAGE_ACCOUNT_NAME", value = azurerm_storage_account.main.name },
              { name = "AZURE_CLIENT_ID", value = azurerm_user_assigned_identity.extractor.client_id },
            ],
            [
              { name = "DJANGO_SECRET_KEY", value = "unused-the-extractor-signs-nothing" },
              { name = "FOUNDRY_API_KEY", secretRef = "foundry-api-key" },
              { name = "FOUNDRY_ENDPOINT", value = azurerm_cognitive_account.foundry.endpoint },
              { name = "FOUNDRY_EMBEDDINGS_DEPLOYMENT", value = azurerm_cognitive_deployment.embeddings.name },
              { name = "FOUNDRY_PDF_DEPLOYMENT", value = azurerm_cognitive_deployment.pdf.name },
              { name = "FOUNDRY_ASSISTANT_DEPLOYMENT", value = azurerm_cognitive_deployment.assistant.name },
            ],
            [for name, value in local.sql_environment : { name = name, value = value }],
          )
        }]
      }
    }
  }

  depends_on = [azurerm_role_assignment.extractor]
}
