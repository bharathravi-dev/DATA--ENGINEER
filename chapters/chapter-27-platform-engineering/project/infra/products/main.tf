# Three teams use the golden-path module. One of them takes shortcuts; policy as code catches it.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

provider "aws" {
  region                      = "ap-south-1"
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

module "orders_delivered" {
  source         = "../modules/data_product"
  name           = "delivered-orders"
  domain         = "orders"
  env            = "prod"
  owner          = "orders-domain-team"
  classification = "confidential"
}

module "riders_shifts" {
  source = "../modules/data_product"
  name   = "rider-shifts"
  domain = "riders"
  env    = "prod"
  owner  = "rider-ops-data"
}

module "marketing_exports" {
  source         = "../modules/data_product"
  name           = "campaign-exports"
  domain         = "marketing"
  env            = "prod"
  owner          = ""
  classification = "confidential"
  public_read    = true
  kms_encryption = false
}
