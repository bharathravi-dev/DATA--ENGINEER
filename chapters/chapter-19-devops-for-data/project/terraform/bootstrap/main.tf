# One-time bootstrap: the bucket that stores every environment's Terraform state. Uses local state itself
# (chicken-and-egg); keep this tiny and rarely changed.
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "aws_endpoint" {
  type    = string
  default = null
}

provider "aws" {
  region                      = "ap-south-1"
  skip_credentials_validation = var.aws_endpoint != null
  skip_metadata_api_check     = var.aws_endpoint != null
  s3_use_path_style           = var.aws_endpoint != null
  endpoints {
    s3  = var.aws_endpoint
    sts = var.aws_endpoint
    iam = var.aws_endpoint
  }
}

resource "aws_s3_bucket" "state" {
  bucket = "foodrun-tfstate"
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled" # recover from a corrupted state file
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
