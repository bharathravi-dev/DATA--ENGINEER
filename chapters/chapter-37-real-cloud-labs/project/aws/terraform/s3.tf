locals {
  bucket = "foodrun-lab-${data.aws_caller_identity.me.account_id}-${var.region}"
}

resource "aws_s3_bucket" "lake" {
  bucket        = local.bucket
  force_destroy = true # lab only: lets `terraform destroy` delete a non-empty bucket
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id

  rule {
    id     = "athena-results-3d"
    status = "Enabled"
    filter {
      prefix = "athena-results/"
    }
    expiration {
      days = 3
    }
  }

  rule {
    id     = "everything-30d"
    status = "Enabled"
    filter {}
    expiration {
      days = 30
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

resource "aws_s3_object" "glue_script" {
  bucket = aws_s3_bucket.lake.id
  key    = "code/foodrun_silver_job.py"
  source = "${path.module}/../glue/foodrun_silver_job.py"
  etag   = filemd5("${path.module}/../glue/foodrun_silver_job.py")
}
