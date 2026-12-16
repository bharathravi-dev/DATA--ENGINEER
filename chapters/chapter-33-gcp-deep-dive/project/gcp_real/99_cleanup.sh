#!/usr/bin/env bash
# Delete what this folder created. NOT RUN here. Check the billing report the next day.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}"
for ds in raw core mart; do bq rm -r -f -d "${PROJECT_ID}:${ds}" || true; done
gcloud pubsub subscriptions delete order-events-to-bq --quiet || true
gcloud pubsub topics delete order-events order-events-dlq --quiet || true
gcloud storage rm -r "gs://${PROJECT_ID}-raw" || true
gcloud iam service-accounts delete "sa-ingest@${PROJECT_ID}.iam.gserviceaccount.com" --quiet || true
gcloud iam service-accounts delete "sa-transform@${PROJECT_ID}.iam.gserviceaccount.com" --quiet || true
echo "Or simply delete the whole sandbox project: gcloud projects delete $PROJECT_ID"
