output "storage_account" {
  value = azurerm_storage_account.lake.name
}

output "data_factory" {
  value = azurerm_data_factory.adf.name
}

output "dfs_endpoint" {
  value = azurerm_storage_account.lake.primary_dfs_endpoint
}
