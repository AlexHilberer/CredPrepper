# The import hosted agent is created by `deploy.sh agents`; Terraform grants what the other identities need around it.
resource "azurerm_role_assignment" "project_pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_cognitive_account_project.main.identity[0].principal_id
}

resource "azurerm_role_assignment" "api_invokes_agent" {
  scope                = azurerm_cognitive_account_project.main.id
  role_definition_name = "Foundry Agent Consumer"
  principal_id         = azurerm_user_assigned_identity.api.principal_id
}

resource "azurerm_role_assignment" "deployer_agents" {
  scope                = azurerm_cognitive_account_project.main.id
  role_definition_name = "Foundry Project Manager"
  principal_id         = data.azurerm_client_config.current.object_id
}

# `manage.py upload_packages` runs on the deployer's machine and queues the work, so it needs the storage data roles.
resource "azurerm_role_assignment" "deployer_storage" {
  for_each             = toset(["Storage Blob Data Contributor", "Storage Queue Data Contributor", "Storage Table Data Contributor"])
  scope                = azurerm_storage_account.main.id
  role_definition_name = each.value
  principal_id         = data.azurerm_client_config.current.object_id
}
