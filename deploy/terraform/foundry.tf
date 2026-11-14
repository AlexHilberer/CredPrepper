# Azure AI Foundry: one resource with a default project and two pay-per-token deployments (nothing is billed while they sit unused).
resource "azurerm_cognitive_account" "foundry" {
  name                          = "ais-certprepper-${local.suffix}"
  resource_group_name           = azurerm_resource_group.main.name
  location                      = azurerm_resource_group.main.location
  kind                          = "AIServices"
  sku_name                      = "S0"
  custom_subdomain_name         = "ais-certprepper-${local.suffix}"
  project_management_enabled    = true
  local_auth_enabled            = false # every caller signs in with its Entra identity
  public_network_access_enabled = true
  tags                          = local.tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_account_project" "main" {
  name                 = "certprepper"
  cognitive_account_id = azurerm_cognitive_account.foundry.id
  location             = azurerm_resource_group.main.location
  display_name         = "CertPrepper"
  description          = "Embeddings and question answering for CertPrepper"
  tags                 = local.tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_deployment" "embeddings" {
  name                 = "embeddings"
  cognitive_account_id = azurerm_cognitive_account.foundry.id

  model {
    format  = "OpenAI"
    name    = "text-embedding-3-small"
    version = "1"
  }

  sku {
    name     = "GlobalStandard"
    capacity = 300 # thousand tokens per minute; billed per token, so a high limit costs nothing while unused and speeds up a backfill
  }

  # A resource accepts only one change at a time, so the project, then the deployments, go one after another.
  depends_on = [azurerm_cognitive_account_project.main]
}

resource "azurerm_cognitive_deployment" "pdf" {
  name                 = "pdf"
  cognitive_account_id = azurerm_cognitive_account.foundry.id

  model {
    format  = "OpenAI"
    name    = "gpt-6.1-terra"
    version = "2026-10-26"
  }

  sku {
    name     = "GlobalStandard"
    capacity = 1000 # thousand tokens per minute (this subscription's quota for gpt-6.1-terra); billed per token, so the limit only decides how fast a bulk import or picture translation can run
  }

  depends_on = [azurerm_cognitive_deployment.embeddings]
}

resource "azurerm_cognitive_deployment" "assistant" {
  name                 = "assistant"
  cognitive_account_id = azurerm_cognitive_account.foundry.id

  model {
    format  = "OpenAI"
    name    = "gpt-6-luna"
    version = "2026-09-22"
  }

  sku {
    name     = "GlobalStandard"
    capacity = 250 # thousand tokens per minute: the most this subscription's quota allows for gpt-6-luna; billed per token
  }

  depends_on = [azurerm_cognitive_deployment.pdf]
}

# Callers reach the models with their identity (the Foundry account has local keys switched off); the deployer's own scripts too.
resource "azurerm_role_assignment" "model_users" {
  for_each = {
    api      = azurerm_user_assigned_identity.api.principal_id
    jobs     = azurerm_user_assigned_identity.jobs.principal_id
    deployer = data.azurerm_client_config.current.object_id
  }
  scope                = azurerm_cognitive_account.foundry.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = each.value
}
