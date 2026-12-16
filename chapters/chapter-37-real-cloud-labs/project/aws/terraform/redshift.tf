# Optional: load gold into Redshift Serverless to practise COPY and a real MPP warehouse.
# Off by default. With enable_redshift = true you pay per RPU-second while queries run
# (60 second minimum per query), plus storage. Storage is small here; compute is the risk.
# max_capacity caps how far it can scale; usage_limit below caps RPU-hours per day.

resource "aws_redshiftserverless_namespace" "lab" {
  count                 = var.enable_redshift ? 1 : 0
  namespace_name        = "foodrun-lab"
  db_name               = "foodrun"
  manage_admin_password = true # password lives in Secrets Manager, never in code
  admin_username        = "foodrun_admin"
  iam_roles             = [aws_iam_role.redshift[0].arn]
}

resource "aws_redshiftserverless_workgroup" "lab" {
  count               = var.enable_redshift ? 1 : 0
  namespace_name      = aws_redshiftserverless_namespace.lab[0].namespace_name
  workgroup_name      = "foodrun-lab"
  base_capacity       = var.redshift_base_rpu
  max_capacity        = var.redshift_base_rpu * 2
  publicly_accessible = false
}

resource "aws_redshiftserverless_usage_limit" "daily" {
  count         = var.enable_redshift ? 1 : 0
  resource_arn  = aws_redshiftserverless_workgroup.lab[0].arn
  usage_type    = "serverless-compute"
  amount        = 2 # RPU-hours per day
  period        = "daily"
  breach_action = "deactivate"
}

data "aws_iam_policy_document" "redshift_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["redshift.amazonaws.com", "redshift-serverless.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "redshift" {
  count              = var.enable_redshift ? 1 : 0
  name               = "foodrun-redshift-role"
  assume_role_policy = data.aws_iam_policy_document.redshift_trust.json
}

resource "aws_iam_role_policy" "redshift" {
  count = var.enable_redshift ? 1 : 0
  name  = "read-gold"
  role  = aws_iam_role.redshift[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject"], Resource = "${aws_s3_bucket.lake.arn}/gold/*" },
      { Effect = "Allow", Action = ["s3:ListBucket"], Resource = aws_s3_bucket.lake.arn }
    ]
  })
}
