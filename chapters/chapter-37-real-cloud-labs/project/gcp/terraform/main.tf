# FoodRun on GCP: GCS landing bucket, BigQuery datasets, a Workflows pipeline, a scheduler job
# (paused), a least-privilege service account and a billing budget.
# NOT RUN here: `terraform validate` passes offline; apply needs a real project with billing.

terraform {
  required_version = ">= 1.10"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.0"
    }
  }
}

variable "project_id" {
  type = string
}

variable "billing_account" {
  description = "Billing account id (XXXXXX-XXXXXX-XXXXXX). Budgets live on the billing account, not the project."
  type        = string
}

variable "region" {
  type    = string
  default = "asia-south1"
}

variable "monthly_budget_usd" {
  type    = number
  default = 5
}

provider "google" {
  project               = var.project_id
  region                = var.region
  billing_project       = var.project_id
  user_project_override = true
  default_labels = {
    project = "foodrun-lab"
    ttl     = "teardown-same-day"
  }
}

data "google_project" "me" {}

resource "google_project_service" "apis" {
  for_each = toset([
    "bigquery.googleapis.com", "storage.googleapis.com", "workflows.googleapis.com",
    "cloudscheduler.googleapis.com", "billingbudgets.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

resource "google_storage_bucket" "lake" {
  name                        = "foodrun-lab-${var.project_id}"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true # lab only

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_bigquery_dataset" "ds" {
  for_each                    = toset(["foodrun_raw", "foodrun_silver", "foodrun_gold"])
  dataset_id                  = each.value
  location                    = var.region
  default_table_expiration_ms = 30 * 24 * 3600 * 1000
  delete_contents_on_destroy  = true # lab only
}

resource "google_service_account" "pipeline" {
  account_id   = "foodrun-pipeline"
  display_name = "FoodRun Workflows pipeline"
}

# Least privilege: run jobs in the project, edit only the FoodRun datasets, read only the bucket.
resource "google_project_iam_member" "job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_bigquery_dataset_iam_member" "editor" {
  for_each   = google_bigquery_dataset.ds
  dataset_id = each.value.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_storage_bucket_iam_member" "reader" {
  bucket = google_storage_bucket.lake.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_workflows_workflow" "pipeline" {
  name            = "foodrun-pipeline"
  region          = var.region
  service_account = google_service_account.pipeline.id
  source_contents = file("${path.module}/../workflows/foodrun_pipeline.yaml")
  depends_on      = [google_project_service.apis]
}

# Paused on purpose: run by hand while learning (gcloud workflows run ...).
resource "google_cloud_scheduler_job" "daily" {
  name      = "foodrun-daily"
  region    = var.region
  schedule  = "0 7 * * *"
  time_zone = "Asia/Kolkata"
  paused    = true

  http_target {
    http_method = "POST"
    uri         = "https://workflowexecutions.googleapis.com/v1/${google_workflows_workflow.pipeline.id}/executions"
    body        = base64encode(jsonencode({ argument = jsonencode({ statements = local.statements }) }))
    oauth_token {
      service_account_email = google_service_account.pipeline.email
    }
  }
}

locals {
  # the three @check statements, split on ';' at end of line
  sql_text   = file("${path.module}/../bigquery/02_silver_gold.sql")
  statements = [for s in split(";\n", local.sql_text) : trimspace(s) if length(regexall("CREATE", s)) > 0]
}

resource "google_billing_budget" "lab" {
  billing_account = var.billing_account
  display_name    = "foodrun-lab-monthly"

  budget_filter {
    projects = ["projects/${data.google_project.me.number}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 0.9
  }
  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }
  # default: emails go to billing admins of the account. Add monitoring_notification_channels for more.
}

output "bucket" {
  value = google_storage_bucket.lake.name
}

output "workflow" {
  value = google_workflows_workflow.pipeline.name
}
