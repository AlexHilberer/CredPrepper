output "resource_group_name" {
  value = azurerm_resource_group.main.name
}

output "web_url" {
  value = local.web_url
}

output "exporter_url" {
  value = local.exporter_url
}

output "web_app_name" {
  value = azurerm_linux_web_app.web.name
}

output "exporter_app_name" {
  value = azurerm_linux_web_app.exporter.name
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
