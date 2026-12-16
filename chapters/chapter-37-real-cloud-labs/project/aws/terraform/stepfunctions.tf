resource "aws_sfn_state_machine" "pipeline" {
  name     = "foodrun-pipeline"
  role_arn = aws_iam_role.sfn.arn
  definition = templatefile("${path.module}/../stepfunctions/pipeline.asl.json", {
    GlueJobName = aws_glue_job.silver.name
    WorkGroup   = aws_athena_workgroup.lab.name
    Bucket      = aws_s3_bucket.lake.id
  })
}

# Daily schedule, created DISABLED: you run the pipeline by hand while learning.
# Flip state to "ENABLED" only if you want it to run (and cost money) every day.
resource "aws_scheduler_schedule" "daily" {
  name                         = "foodrun-daily"
  schedule_expression          = "cron(30 1 * * ? *)" # 01:30 UTC = 07:00 IST
  schedule_expression_timezone = "UTC"
  state                        = "DISABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_sfn_state_machine.pipeline.arn
    role_arn = aws_iam_role.scheduler.arn
  }
}

data "aws_iam_policy_document" "scheduler_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "foodrun-scheduler-role"
  assume_role_policy = data.aws_iam_policy_document.scheduler_trust.json
}

resource "aws_iam_role_policy" "scheduler" {
  name = "start-pipeline"
  role = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "states:StartExecution", Resource = aws_sfn_state_machine.pipeline.arn }]
  })
}
