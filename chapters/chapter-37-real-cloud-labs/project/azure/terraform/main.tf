# FoodRun on Azure: ADLS Gen2 landing zone + Azure Data Factory (JSON -> Parquet) + a budget.
# The transform runs in a Microsoft Fabric warehouse on the free 60-day Fabric trial
# (see ../fabric/), so the only Azure bill here is storage and a few ADF activity runs.
# NOT RUN here: `terraform validate` passes offline; apply needs a real subscription.

terraform {
  required_version = ">= 1.10"
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.0"
    }
  }
}

provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false # lab only: destroy removes everything
    }
  }
  subscription_id = var.subscription_id
}

variable "subscription_id" {
  type = string
}

variable "location" {
  type    = string
  default = "centralindia"
}

variable "alert_email" {
  type = string
}

variable "monthly_budget_usd" {
  type    = number
  default = 5
}

variable "budget_start" {
  description = "First day of the current month, RFC 3339. Azure requires the start to be the 1st."
  type        = string
  default     = "2026-12-01T00:00:00Z"
}

resource "random_string" "suffix" {
  length  = 6
  upper   = false
  special = false
}

locals {
  tags = { project = "foodrun-lab", ttl = "teardown-same-day" }
}

resource "azurerm_resource_group" "lab" {
  name     = "rg-foodrun-lab"
  location = var.location
  tags     = local.tags
}

resource "azurerm_storage_account" "lake" {
  name                            = "stfoodrun${random_string.suffix.result}"
  resource_group_name             = azurerm_resource_group.lab.name
  location                        = azurerm_resource_group.lab.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS" # cheapest; a lab does not need geo-redundancy
  account_kind                    = "StorageV2"
  is_hns_enabled                  = true # this is what makes it ADLS Gen2
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = true # needed for the SAS the Fabric COPY INTO uses; turn off in production
  tags                            = local.tags
}

resource "azurerm_storage_data_lake_gen2_filesystem" "zone" {
  for_each           = toset(["landing", "bronze"])
  name               = each.value
  storage_account_id = azurerm_storage_account.lake.id
}

resource "azurerm_storage_management_policy" "expire" {
  storage_account_id = azurerm_storage_account.lake.id
  rule {
    name    = "expire-30d"
    enabled = true
    filters {
      blob_types = ["blockBlob"]
    }
    actions {
      base_blob {
        delete_after_days_since_modification_greater_than = 30
      }
    }
  }
}

resource "azurerm_data_factory" "adf" {
  name                = "adf-foodrun-${random_string.suffix.result}"
  resource_group_name = azurerm_resource_group.lab.name
  location            = azurerm_resource_group.lab.location
  identity {
    type = "SystemAssigned"
  }
  tags = local.tags
}

# ADF reads and writes the lake with its managed identity: no keys in linked services.
resource "azurerm_role_assignment" "adf_lake" {
  scope                = azurerm_storage_account.lake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_data_factory.adf.identity[0].principal_id
}

resource "azurerm_consumption_budget_resource_group" "lab" {
  name              = "budget-foodrun-lab"
  resource_group_id = azurerm_resource_group.lab.id
  amount            = var.monthly_budget_usd
  time_grain        = "Monthly"

  time_period {
    start_date = var.budget_start
  }

  notification {
    enabled        = true
    threshold      = 50
    operator       = "GreaterThan"
    threshold_type = "Actual"
    contact_emails = [var.alert_email]
  }

  notification {
    enabled        = true
    threshold      = 100
    operator       = "GreaterThan"
    threshold_type = "Forecasted"
    contact_emails = [var.alert_email]
  }
}
