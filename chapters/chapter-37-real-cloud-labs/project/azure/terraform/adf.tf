resource "azurerm_data_factory_linked_service_data_lake_storage_gen2" "lake" {
  name                 = "ls_foodrun_lake"
  data_factory_id      = azurerm_data_factory.adf.id
  url                  = azurerm_storage_account.lake.primary_dfs_endpoint
  use_managed_identity = true
}

resource "azurerm_data_factory_dataset_json" "landing_events" {
  name                = "ds_landing_order_events"
  data_factory_id     = azurerm_data_factory.adf.id
  linked_service_name = azurerm_data_factory_linked_service_data_lake_storage_gen2.lake.name
  encoding            = "UTF-8"

  azure_blob_storage_location {
    container            = "landing"
    path                 = "@dataset().dt_folder"
    dynamic_path_enabled = true
    filename             = "part-000.jsonl"
  }

  parameters = {
    dt_folder = "order_events/dt=2026-12-01"
  }
}

resource "azurerm_data_factory_dataset_parquet" "bronze_events" {
  name                = "ds_bronze_order_events"
  data_factory_id     = azurerm_data_factory.adf.id
  linked_service_name = azurerm_data_factory_linked_service_data_lake_storage_gen2.lake.name
  compression_codec   = "snappy"

  azure_blob_storage_location {
    container            = "bronze"
    path                 = "@dataset().dt_folder"
    dynamic_path_enabled = true
    filename             = "part-000.parquet"
  }

  parameters = {
    dt_folder = "order_events/dt=2026-12-01"
  }
}

resource "azurerm_data_factory_pipeline" "landing_to_bronze" {
  name            = "pl_foodrun_landing_to_bronze"
  data_factory_id = azurerm_data_factory.adf.id
  parameters = {
    dt_list = "[\"2026-12-01\"]"
  }
  activities_json = file("${path.module}/../adf/pipeline_activities.json")
  depends_on = [
    azurerm_data_factory_dataset_json.landing_events,
    azurerm_data_factory_dataset_parquet.bronze_events,
  ]
}
