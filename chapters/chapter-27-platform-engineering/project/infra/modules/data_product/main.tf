# A golden-path module: every data product gets the same storage, encryption and access shape.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

variable "name" {
  type = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,40}$", var.name))
    error_message = "name: lowercase letters, digits and dashes, 3-41 chars."
  }
}
variable "domain" { type = string }
variable "env" {
  type = string
  validation {
    condition     = contains(["dev", "test", "prod"], var.env)
    error_message = "env must be dev, test or prod."
  }
}
variable "owner" { type = string }
variable "classification" {
  type    = string
  default = "internal"
}
variable "public_read" {
  type    = bool
  default = false     # the module allows it only so the policy lab can show it being blocked
}
variable "kms_encryption" {
  type    = bool
  default = true
}

locals {
  bucket = "foodrun-${var.env}-${var.domain}-${var.name}"
  tags = {
    domain         = var.domain
    env            = var.env
    owner          = var.owner
    classification = var.classification
    managed_by     = "terraform"
  }
}

resource "aws_kms_key" "this" {
  count               = var.kms_encryption ? 1 : 0
  description         = "CMK for ${local.bucket}"
  enable_key_rotation = true
  tags                = local.tags
}

resource "aws_s3_bucket" "this" {
  bucket = local.bucket
  tags   = local.tags
}

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  count  = var.kms_encryption ? 1 : 0
  bucket = aws_s3_bucket.this.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.this[0].arn
    }
  }
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = !var.public_read
  block_public_policy     = !var.public_read
  ignore_public_acls      = !var.public_read
  restrict_public_buckets = !var.public_read
}

output "bucket" { value = aws_s3_bucket.this.bucket }
