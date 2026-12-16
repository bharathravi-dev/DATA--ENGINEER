#!/usr/bin/env bash
# FoodRun on GCP: deploy, upload, tables, run, verify, audit, teardown (gcloud + bq CLIs).
# NOT RUN here (no project). Read each step before you run it.
#
#   gcloud auth login && gcloud auth application-default login
#   export TF_VAR_project_id=<project> TF_VAR_billing_account=<XXXXXX-XXXXXX-XXXXXX>
#   ./gcp/scripts/foodrun_gcp.sh deploy | upload | tables | run | verify | audit | teardown
set -euo pipefail
cd "$(dirname "$0")/.."
P=${TF_VAR_project_id:?set TF_VAR_project_id}
REGION=asia-south1
BUCKET=foodrun-lab-$P
tf() { terraform -chdir=terraform "$@"; }
bqq() { bq --project_id="$P" --location="$REGION" query --use_legacy_sql=false --maximum_bytes_billed=1000000000 "$@"; }

statements_json() {  # the 3 statements of 02_silver_gold.sql as {"statements": [...]}
  python3 - <<'PY'
import json, re
text = open("bigquery/02_silver_gold.sql").read()
parts = [p.strip() for p in re.split(r";\s*\n", text) if "CREATE" in p]
print(json.dumps({"statements": parts}))
PY
}

case "${1:-}" in
  deploy)
    tf init -input=false
    tf apply -input=false -auto-approve -target=google_project_service.apis -target=google_billing_budget.lab
    tf apply -input=false
    ;;
  upload)
    gcloud storage cp -r ../data/raw "gs://$BUCKET/"
    ;;
  tables)
    sed "s/\${BUCKET}/$BUCKET/g" bigquery/01_raw_tables.sql | bqq
    ;;
  run)
    gcloud workflows run foodrun-pipeline --location="$REGION" --data="$(statements_json)"
    ;;
  verify)
    # a dry run first: shows bytes that WOULD be billed without running anything
    bqq --dry_run "SELECT * FROM foodrun_gold.daily_city"
    bqq --format=pretty "SELECT order_date, city, orders, revenue FROM foodrun_gold.daily_city ORDER BY 1, 2 LIMIT 10"
    ;;
  audit)
    left=0
    gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 && { echo "LEFT: bucket $BUCKET"; left=1; }
    for d in foodrun_raw foodrun_silver foodrun_gold; do
      bq --project_id="$P" show "$d" >/dev/null 2>&1 && { echo "LEFT: dataset $d"; left=1; }
    done
    gcloud workflows describe foodrun-pipeline --location="$REGION" >/dev/null 2>&1 && { echo "LEFT: workflow"; left=1; }
    gcloud scheduler jobs describe foodrun-daily --location="$REGION" >/dev/null 2>&1 && { echo "LEFT: scheduler job"; left=1; }
    [[ $left == 0 ]] && echo "audit: nothing left" || exit 1
    ;;
  teardown)
    tf destroy -input=false -auto-approve
    "$0" audit
    echo "Strongest teardown on GCP: delete the whole lab project (gcloud projects delete $P)."
    ;;
  *) echo "usage: $0 deploy|upload|tables|run|verify|audit|teardown"; exit 2 ;;
esac
