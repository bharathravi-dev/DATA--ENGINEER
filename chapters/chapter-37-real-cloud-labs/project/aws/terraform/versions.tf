terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
  # For a solo lab, local state is fine. Never commit terraform.tfstate: it can hold secrets.
  # For a team, use an S3 backend with use_lockfile = true (S3-native locking, no DynamoDB table).
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      project = "foodrun-lab"
      owner   = var.owner
      ttl     = "teardown-same-day"
    }
  }
}

data "aws_caller_identity" "me" {}
