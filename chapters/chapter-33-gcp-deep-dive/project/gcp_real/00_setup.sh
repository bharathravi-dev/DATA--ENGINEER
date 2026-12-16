#!/usr/bin/env bash
# One-time setup for the FoodRun sandbox. NOT RUN in the course environment.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}" "${REGION:=asia-south1}"
gcloud config set project "$PROJECT_ID"
gcloud services enable bigquery.googleapis.com pubsub.googleapis.com storage.googleapis.com \
  dataflow.googleapis.com dataproc.googleapis.com bigquerydatatransfer.googleapis.com

# Landing bucket: uniform access, no public access, lifecycle to cheaper classes
gcloud storage buckets create "gs://${PROJECT_ID}-raw" --location="$REGION" \
  --uniform-bucket-level-access --public-access-prevention
cat > /tmp/lifecycle.json <<'JSON'
{"rule": [
  {"action": {"type": "SetStorageClass", "storageClass": "NEARLINE"}, "condition": {"age": 30}},
  {"action": {"type": "SetStorageClass", "storageClass": "COLDLINE"}, "condition": {"age": 90}},
  {"action": {"type": "Delete"}, "condition": {"age": 2555}}
]}
JSON
gcloud storage buckets update "gs://${PROJECT_ID}-raw" --lifecycle-file=/tmp/lifecycle.json

# Datasets per layer (BigQuery datasets are regional; keep them next to the bucket)
for ds in raw core mart; do
  bq --location="$REGION" mk --dataset --description "FoodRun $ds layer" "${PROJECT_ID}:${ds}"
done

# Pub/Sub
gcloud pubsub topics create order-events order-events-dlq

# Service accounts: one per job, least privilege
gcloud iam service-accounts create sa-ingest --display-name "FoodRun ingestion"
gcloud iam service-accounts create sa-transform --display-name "FoodRun transformations"
SA_INGEST="sa-ingest@${PROJECT_ID}.iam.gserviceaccount.com"
SA_TRANSFORM="sa-transform@${PROJECT_ID}.iam.gserviceaccount.com"
gcloud storage buckets add-iam-policy-binding "gs://${PROJECT_ID}-raw" \
  --member="serviceAccount:${SA_INGEST}" --role=roles/storage.objectCreator
bq add-iam-policy-binding --member="serviceAccount:${SA_INGEST}" --role=roles/bigquery.dataEditor "${PROJECT_ID}:raw"
bq add-iam-policy-binding --member="serviceAccount:${SA_TRANSFORM}" --role=roles/bigquery.dataViewer "${PROJECT_ID}:raw"
for ds in core mart; do
  bq add-iam-policy-binding --member="serviceAccount:${SA_TRANSFORM}" --role=roles/bigquery.dataEditor "${PROJECT_ID}:${ds}"
done
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:${SA_TRANSFORM}" --role=roles/bigquery.jobUser
echo "setup done"
