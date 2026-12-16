#!/usr/bin/env bash
# Pub/Sub writes straight into BigQuery with a BigQuery subscription: no Dataflow job for simple ingestion.
# NOT RUN in the course environment.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}"
bq mk --table "${PROJECT_ID}:raw.order_events_ps" \
  subscription_name:STRING,message_id:STRING,publish_time:TIMESTAMP,data:STRING,attributes:STRING
gcloud pubsub subscriptions create order-events-to-bq --topic=order-events \
  --bigquery-table="${PROJECT_ID}:raw.order_events_ps" --write-metadata \
  --dead-letter-topic=order-events-dlq --max-delivery-attempts=5
# Pub/Sub's service agent must be able to publish to the DLQ and write to the table:
PN=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
gcloud pubsub topics add-iam-policy-binding order-events-dlq \
  --member="serviceAccount:service-${PN}@gcp-sa-pubsub.iam.gserviceaccount.com" --role=roles/pubsub.publisher
gcloud pubsub topics publish order-events --message='{"event_id":"e1","order_id":1001,"status":"placed"}'
echo "then: SELECT * FROM raw.order_events_ps ORDER BY publish_time DESC LIMIT 10"
