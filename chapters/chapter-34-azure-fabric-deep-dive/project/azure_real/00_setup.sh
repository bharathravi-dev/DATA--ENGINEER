#!/usr/bin/env bash
# FoodRun sandbox on Azure. NOT RUN in the course environment.
set -euo pipefail
: "${RG:=rg-foodrun-sandbox}" "${LOCATION:=centralindia}"
SUFFIX=$RANDOM
SA="stfoodrun${SUFFIX}"; EH="evhns-foodrun-${SUFFIX}"; KV="kv-foodrun-${SUFFIX}"
az group create -n "$RG" -l "$LOCATION"

# ADLS Gen2 = a storage account with the hierarchical namespace on; no public blob access; Entra ID auth only
az storage account create -n "$SA" -g "$RG" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 \
  --hns true --allow-blob-public-access false --allow-shared-key-access false --min-tls-version TLS1_2
az storage fs create -n lakehouse --account-name "$SA" --auth-mode login
az storage fs directory create -n raw/orders -f lakehouse --account-name "$SA" --auth-mode login

# Lifecycle: cool after 30 days, cold after 90, delete raw after 7 years
cat > /tmp/policy.json <<'JSON'
{"rules": [{"enabled": true, "name": "raw-tiering", "type": "Lifecycle",
  "definition": {"filters": {"blobTypes": ["blockBlob"], "prefixMatch": ["lakehouse/raw/"]},
    "actions": {"baseBlob": {"tierToCool": {"daysAfterModificationGreaterThan": 30},
                             "tierToCold": {"daysAfterModificationGreaterThan": 90},
                             "delete": {"daysAfterModificationGreaterThan": 2555}}}}}]}
JSON
az storage account management-policy create --account-name "$SA" -g "$RG" --policy @/tmp/policy.json

# Event Hubs: Standard tier, 4 partitions, 2 consumer groups, capture to the lake is optional
az eventhubs namespace create -n "$EH" -g "$RG" -l "$LOCATION" --sku Standard --capacity 1
az eventhubs eventhub create -n orders --namespace-name "$EH" -g "$RG" --partition-count 4 --cleanup-policy Delete --retention-time 72
az eventhubs eventhub consumer-group create -n lakehouse --eventhub-name orders --namespace-name "$EH" -g "$RG"
az eventhubs eventhub consumer-group create -n realtime --eventhub-name orders --namespace-name "$EH" -g "$RG"

# Key Vault for secrets (RBAC mode), and RBAC for yourself on the lake
az keyvault create -n "$KV" -g "$RG" -l "$LOCATION" --enable-rbac-authorization true
ME=$(az ad signed-in-user show --query id -o tsv)
SCOPE=$(az storage account show -n "$SA" -g "$RG" --query id -o tsv)
az role assignment create --assignee "$ME" --role "Storage Blob Data Contributor" --scope "$SCOPE"
echo "storage=$SA eventhubs=$EH keyvault=$KV"
echo "In Fabric: create a workspace on your trial capacity, a Lakehouse, and a shortcut to abfss://lakehouse@$SA.dfs.core.windows.net/raw"
