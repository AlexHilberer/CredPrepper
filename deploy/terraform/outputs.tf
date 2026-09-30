output "resource_group_name" {
  value = azurerm_resource_group.main.name
}

output "web_url" {
  value = local.web_url
}

output "web_app_name" {
  value = azurerm_linux_web_app.web.name
}

output "worker_job_name" {
  value = azurerm_container_app_job.worker.name
}

output "nightly_job_name" {
  value = azurerm_container_app_job.nightly.name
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
