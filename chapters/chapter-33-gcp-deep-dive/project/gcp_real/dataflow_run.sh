#!/usr/bin/env bash
# Run lab 06's Beam pipeline on Dataflow. NOT RUN in the course environment.
# Point the pipeline at gs:// paths by editing run() or adding --input/--output arguments.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}" "${REGION:=asia-south1}"
gcloud storage cp ../data/out/orders.jsonl "gs://${PROJECT_ID}-raw/beam/orders.jsonl"
python ../labs/lab_06_beam_batch.py \
  --runner=DataflowRunner --project="$PROJECT_ID" --region="$REGION" \
  --temp_location="gs://${PROJECT_ID}-raw/tmp" \
  --service_account_email="sa-transform@${PROJECT_ID}.iam.gserviceaccount.com" \
  --max_num_workers=2
# Watch it in the console: Dataflow > Jobs. Look at the graph, step timings and worker logs.
