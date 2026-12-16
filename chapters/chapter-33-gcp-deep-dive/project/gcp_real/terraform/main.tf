# The FoodRun sandbox as code. NOT RUN here. terraform init && terraform plan -var project_id=...
terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "~> 7.0" }
  }
}

variable "project_id" { type = string }
variable "region" {
  type    = string
  default = "asia-south1"
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_storage_bucket" "raw" {
  name                        = "${var.project_id}-raw"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  lifecycle_rule {
    condition { age = 30 }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }
  lifecycle_rule {
    condition { age = 90 }
    action {
      type          = "SetStorageClass"
      storage_class = "COLDLINE"
    }
  }
}

resource "google_bigquery_dataset" "layer" {
  for_each   = toset(["raw", "core", "mart"])
  dataset_id = each.key
  location   = var.region
}

resource "google_pubsub_topic" "order_events" { name = "order-events" }
resource "google_pubsub_topic" "order_events_dlq" { name = "order-events-dlq" }

resource "google_service_account" "transform" {
  account_id   = "sa-transform"
  display_name = "FoodRun transformations"
}

resource "google_bigquery_dataset_iam_member" "transform_write" {
  for_each   = toset(["core", "mart"])
  dataset_id = google_bigquery_dataset.layer[each.key].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.transform.email}"
}

resource "google_project_iam_member" "transform_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.transform.email}"
}
