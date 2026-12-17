# A reusable "data lake" module: a lake bucket with guardrails, a Glue database, and a least-privilege role
# for the ETL job. Each environment calls it with its own settings (envs/dev, envs/prod).

locals {
  bucket = "${var.name_prefix}-lake-${var.env}"
  tags   = merge(var.tags, { env = var.env, managed_by = "terraform", module = "data_lake" })
}

resource "aws_s3_bucket" "lake" {
  bucket        = local.bucket
  force_destroy = var.force_destroy
  tags          = local.tags
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "lake" {
  bucket = aws_s3_bucket.lake.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    id     = "raw-expiry"
    status = "Enabled"
    filter {
      prefix = "raw/"
    }
    expiration {
      days = var.raw_retention_days
    }
    noncurrent_version_expiration {
      noncurrent_days = 7
    }
  }
}

resource "aws_glue_catalog_database" "curated" {
  name = "${var.name_prefix}_curated_${var.env}"
}

data "aws_iam_policy_document" "assume_glue" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["glue.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "etl" {
  statement {
    sid       = "ReadRawWriteCurated"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["${aws_s3_bucket.lake.arn}/raw/*", "${aws_s3_bucket.lake.arn}/curated/*"]
  }
  statement {
    sid       = "ListLake"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.lake.arn]
  }
}

resource "aws_iam_role" "etl" {
  name               = "${var.name_prefix}-etl-${var.env}"
  assume_role_policy = data.aws_iam_policy_document.assume_glue.json
  tags               = local.tags
}

resource "aws_iam_role_policy" "etl" {
  name   = "etl-least-privilege"
  role   = aws_iam_role.etl.id
  policy = data.aws_iam_policy_document.etl.json
}
