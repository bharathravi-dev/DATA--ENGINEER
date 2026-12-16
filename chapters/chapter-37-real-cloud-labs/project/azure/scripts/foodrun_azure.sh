#!/usr/bin/env bash
# FoodRun on Azure: deploy, upload, run ADF, audit, teardown. Uses the az CLI.
# NOT RUN here (no subscription). Read each step before you run it.
#
#   az login && az account set --subscription <id>
#   export TF_VAR_subscription_id=<id> TF_VAR_alert_email=you@example.com
#   ./azure/scripts/foodrun_azure.sh deploy | upload | run | audit | teardown
set -euo pipefail
cd "$(dirname "$0")/.."
RG=rg-foodrun-lab
tf() { terraform -chdir=terraform "$@"; }

case "${1:-}" in
  deploy)
    tf init -input=false
    # budget first, then the rest
    tf apply -input=false -auto-approve -target=azurerm_resource_group.lab -target=azurerm_consumption_budget_resource_group.lab
    tf apply -input=false
    ;;
  upload)
    SA=$(tf output -raw storage_account)
    # --auth-mode login uses your Entra ID identity: you need "Storage Blob Data Contributor" on the account
    az storage fs directory upload --account-name "$SA" --auth-mode login -f landing \
       -s ../data/raw/order_events -d order_events --recursive
    az storage fs directory upload --account-name "$SA" --auth-mode login -f landing \
       -s ../data/raw/restaurants -d restaurants --recursive
    ;;
  run)
    ADF=$(tf output -raw data_factory)
    DTS=$(ls ../data/raw/order_events | sed 's/dt=//' | python3 -c 'import json,sys;print(json.dumps([l.strip() for l in sys.stdin]))')
    RUN=$(az datafactory pipeline create-run -g "$RG" --factory-name "$ADF" \
          --name pl_foodrun_landing_to_bronze --parameters "{\"dt_list\": $(printf %s "$DTS" | python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))')}" \
          --query runId -o tsv)
    echo "run $RUN started"
    while true; do
      ST=$(az datafactory pipeline-run show -g "$RG" --factory-name "$ADF" --run-id "$RUN" --query status -o tsv)
      echo "status: $ST"; [[ "$ST" == "InProgress" || "$ST" == "Queued" ]] || break; sleep 20
    done
    [[ "$ST" == "Succeeded" ]]
    echo "next: run fabric/01_setup_and_load.sql then fabric/02_silver_gold.sql in your Fabric warehouse"
    ;;
  audit)
    if [[ "$(az group exists -n "$RG")" == "true" ]]; then
      az resource list -g "$RG" --query "[].{type:type,name:name}" -o table
      echo "audit: resource group $RG still exists"; exit 1
    fi
    echo "audit: nothing left in $RG"
    ;;
  teardown)
    tf destroy -input=false -auto-approve
    # belt and braces if state was lost: deleting the group deletes everything in it
    if [[ "$(az group exists -n "$RG")" == "true" ]]; then az group delete -n "$RG" --yes; fi
    "$0" audit
    echo "Fabric: delete the FoodRun workspace in app.fabric.microsoft.com (trial items stop at trial end anyway)"
    ;;
  *) echo "usage: $0 deploy|upload|run|audit|teardown"; exit 2 ;;
esac
