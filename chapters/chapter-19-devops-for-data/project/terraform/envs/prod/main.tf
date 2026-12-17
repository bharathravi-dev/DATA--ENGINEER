# FoodRun prod environment. State lives in the S3 backend (one state file per environment).
terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
  backend "s3" {
    bucket       = "foodrun-tfstate"
    key          = "prod/terraform.tfstate"
    region       = "ap-south-1"
    use_lockfile = true # S3-native state locking (Terraform 1.10+), no DynamoDB table needed
  }
}

provider "aws" {
  region = "ap-south-1"
  default_tags {
    tags = { project = "foodrun", team = "data-platform", cost_center = "data" }
  }
  # Local emulator only (lab): set TF_VAR_aws_endpoint=http://127.0.0.1:5000. On real AWS leave it null.
  skip_credentials_validation = var.aws_endpoint != null
  skip_metadata_api_check     = var.aws_endpoint != null
  s3_use_path_style           = var.aws_endpoint != null
  endpoints {
    s3   = var.aws_endpoint
    iam  = var.aws_endpoint
    sts  = var.aws_endpoint
    glue = var.aws_endpoint
  }
}

variable "aws_endpoint" {
  description = "Override AWS endpoints (local emulator). null = real AWS."
  type        = string
  default     = null
}

module "lake" {
  source             = "../../modules/data_lake"
  env                = "prod"
  raw_retention_days = 90
  force_destroy      = false
}

output "lake" {
  value = module.lake
}
