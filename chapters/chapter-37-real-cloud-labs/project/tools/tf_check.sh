#!/usr/bin/env bash
# terraform fmt -check and validate for the AWS, Azure and GCP modules, without a cloud account.
# validate needs the providers. With normal internet, `terraform init` downloads them.
# Behind a firewall, download them from releases.hashicorp.com into a filesystem mirror and
# point TF_CLI_CONFIG_FILE at a file like:
#   provider_installation { filesystem_mirror { path = "/path/to/mirror" } }
set -euo pipefail
cd "$(dirname "$0")/.."
TF=${TERRAFORM_BIN:-terraform}
for m in aws/terraform azure/terraform gcp/terraform; do
  echo "== $m"
  "$TF" -chdir="$m" fmt -check -recursive
  "$TF" -chdir="$m" init -backend=false -input=false > /dev/null
  "$TF" -chdir="$m" validate -no-color
done
