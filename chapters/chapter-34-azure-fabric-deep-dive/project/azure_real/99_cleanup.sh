#!/usr/bin/env bash
# Delete everything the sandbox created. NOT RUN here. Also pause or delete the Fabric capacity/workspace.
set -euo pipefail
: "${RG:=rg-foodrun-sandbox}"
az group delete -n "$RG" --yes --no-wait
echo "Deleting $RG. Key Vault is soft-deleted: purge it with 'az keyvault purge -n <name>' if you need the name again."
