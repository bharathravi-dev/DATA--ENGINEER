output "bucket" {
  value = aws_s3_bucket.lake.id
}

output "state_machine_arn" {
  value = aws_sfn_state_machine.pipeline.arn
}

output "athena_workgroup" {
  value = aws_athena_workgroup.lab.name
}

output "next_steps" {
  value = <<-EOT
    1. python aws/scripts/foodrun_aws.py upload
    2. python aws/scripts/foodrun_aws.py tables
    3. python aws/scripts/foodrun_aws.py run && python aws/scripts/foodrun_aws.py verify
    4. terraform destroy  (then: python aws/scripts/foodrun_aws.py audit)
  EOT
}
