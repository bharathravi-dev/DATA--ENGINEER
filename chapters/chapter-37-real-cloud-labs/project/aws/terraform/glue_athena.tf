resource "aws_glue_catalog_database" "db" {
  for_each = toset(local.dbs)
  name     = each.value
}

resource "aws_glue_job" "silver" {
  name              = "foodrun-silver"
  role_arn          = aws_iam_role.glue.arn
  glue_version      = "5.1"
  worker_type       = "G.1X"
  number_of_workers = 2
  execution_class   = "FLEX" # cheaper, may start a little later: fine for a daily batch
  timeout           = 15     # minutes: a stuck job cannot burn money all night
  max_retries       = 0

  command {
    name            = "glueetl"
    python_version  = "3"
    script_location = "s3://${aws_s3_bucket.lake.id}/${aws_s3_object.glue_script.key}"
  }

  default_arguments = {
    "--job-bookmark-option" = "job-bookmark-disable"
    "--enable-metrics"      = "true"
  }
}

resource "aws_athena_workgroup" "lab" {
  name          = "foodrun-lab"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = 1000000000 # 1 GB per query, then Athena cancels it

    engine_version {
      selected_engine_version = "Athena engine version 3"
    }

    result_configuration {
      output_location = "s3://${aws_s3_bucket.lake.id}/athena-results/"
    }
  }
}
