output "resource_group_name" {
  value = azurerm_resource_group.main.name
}

output "site_url" {
  value = local.site_url
}

output "static_web_app_name" {
  value = azurerm_static_web_app.main.name
}

output "static_web_deployment_token" {
  value     = azurerm_static_web_app.main.api_key
  sensitive = true
}

output "function_app_name" {
  value = azurerm_function_app_flex_consumption.api.name
}

output "worker_job_name" {
  value = azapi_resource.worker.name
}

output "weekly_job_name" {
  value = one(azurerm_container_app_job.weekly[*].name)
}

output "importer_job_name" {
  value = azurerm_container_app_job.importer.name
}

output "registry_name" {
  value = azurerm_container_registry.main.name
}

output "storage_account_name" {
  value = azurerm_storage_account.main.name
}

output "key_vault_name" {
  value = azurerm_key_vault.main.name
}

output "foundry_endpoint" {
  value = azurerm_cognitive_account.foundry.endpoint
}

output "foundry_deployments" {
  value = { embeddings = azurerm_cognitive_deployment.embeddings.name, pdf = azurerm_cognitive_deployment.pdf.name, assistant = azurerm_cognitive_deployment.assistant.name }
}

output "appinsights_connection_string" {
  value       = azurerm_application_insights.api.connection_string
  sensitive   = true # printed on purpose by `terraform output -raw` for the frontend build
  description = "Built into the frontend for page views and error reports (not a secret: browsers see it)."
}


output "backup_job_name" {
  value = one(azurerm_container_app_job.backup[*].name)
}

output "backup_location" {
  value       = var.backup_storage_account_id == "" ? "${azurerm_storage_account.main.name}/backups" : "${local.backup_account}/backups"
  description = "Storage account and container that hold the backups"
}

output "mcp_url" {
  value = "${local.mcp_url}/mcp"
}

output "sql_server_name" {
  value = try(one(azurerm_mssql_server.main[*].name), "")
}

output "sql_database_name" {
  value = try(one(azapi_resource.sql_database[*].name), "")
}

# name:client id:roles specs for `manage.py ensure_sql_users`; the jobs identity is the SQL admin and needs no user.
output "sql_users" {
  value = local.sql_enabled ? join(" ", [
    "${azurerm_user_assigned_identity.api.name}:${azurerm_user_assigned_identity.api.client_id}:db_datareader,db_datawriter",
    "${azurerm_user_assigned_identity.extractor.name}:${azurerm_user_assigned_identity.extractor.client_id}:db_datareader,db_datawriter",
    "${azurerm_user_assigned_identity.mcp.name}:${azurerm_user_assigned_identity.mcp.client_id}:db_datareader,db_datawriter",
  ]) : ""
}

output "foundry_account_name" {
  value = azurerm_cognitive_account.foundry.name
}

output "foundry_project_name" {
  value = azurerm_cognitive_account_project.main.name
}

# Environment of the import hosted agent (JSON), read by `deploy.sh agents`.
output "agent_environment" {
  value = jsonencode(merge({
    DEBUG                         = "0"
    DJANGO_SECRET_KEY             = "unused-the-agent-signs-nothing"
    STORAGE_ACCOUNT_NAME          = azurerm_storage_account.main.name
    FOUNDRY_AUTH                  = "entra"
    FOUNDRY_ENDPOINT              = azurerm_cognitive_account.foundry.endpoint
    FOUNDRY_EMBEDDINGS_DEPLOYMENT = azurerm_cognitive_deployment.embeddings.name
    FOUNDRY_PDF_DEPLOYMENT        = azurerm_cognitive_deployment.pdf.name
    FOUNDRY_ASSISTANT_DEPLOYMENT  = azurerm_cognitive_deployment.assistant.name
    PYTHONNOUSERSITE              = "1"
  }, local.sql_environment))
}
