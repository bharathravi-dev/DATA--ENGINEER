# 07: Terraform Modules and Environments

> One module, called once per environment, is how the same lake gets built for dev, test and prod with only the differences that should differ. This lesson applies FoodRun's `data_lake` module to dev and prod, shows variable validation, and finds out what `destroy` does when prod has data.

## What you'll learn
- Writing a reusable module: inputs, outputs, guardrails
- Layouts for environments: directories vs workspaces, one state per environment
- Variable validation, `force_destroy`, `prevent_destroy`
- An Azure version: storage account, ADLS Gen2 and a Databricks workspace

**Lab:** [project/labs/lab_07_terraform_modules_envs.py](project/labs/lab_07_terraform_modules_envs.py) · output [results/labs/lab_07_terraform_modules_envs.txt](project/results/labs/lab_07_terraform_modules_envs.txt)

---

## 1. The module
```
terraform/
  bootstrap/            state bucket (local state, run once)
  modules/data_lake/    variables.tf  main.tf  outputs.tf
  envs/dev/main.tf      backend key dev/terraform.tfstate,  module "lake" { env = "dev",  raw_retention_days = 7,  force_destroy = true }
  envs/prod/main.tf     backend key prod/terraform.tfstate, module "lake" { env = "prod", raw_retention_days = 90, force_destroy = false }
```
[modules/data_lake/main.tf](project/terraform/modules/data_lake/main.tf) creates the lake bucket with the guardrails every lake bucket needs (public access block, versioning, KMS encryption with bucket keys, lifecycle expiry of `raw/`, noncurrent version expiry), a Glue database, and an IAM role for the ETL job with a scoped policy. Callers can't forget encryption, because the module doesn't offer a way to turn it off. That's the point of a module: **encode the standard once**.

Inputs with validation ([variables.tf](project/terraform/modules/data_lake/variables.tf)):
```hcl
variable "env" {
  type = string
  validation {
    condition     = contains(["dev", "test", "prod"], var.env)
    error_message = "env must be dev, test or prod."
  }
}
variable "force_destroy" {
  description = "Allow terraform destroy to delete a non-empty bucket (dev only!)"
  type        = bool
  default     = false               # safe default; dev opts in
}
```
Module design tips:
- Small, focused interfaces: a handful of inputs with safe defaults, outputs for what callers need (names, ARNs).
- Version shared modules (a git tag `?ref=v1.4.0` or a private registry) so a change to the module doesn't hit every environment at once.
- Don't wrap a single resource in a module for its own sake; wrap a *standard* (a lake bucket with its controls, a workspace with its networking).
- Public registry modules (`terraform-aws-modules/s3-bucket/aws`) are fine, but pin versions and read what they create.

## 2. Same code, different settings
```
foodrun-lake-dev : raw expires after  7 days, tags env=dev team=data-platform
foodrun-lake-prod: raw expires after 90 days, tags env=prod team=data-platform
state files: ['dev/terraform.tfstate', 'prod/terraform.tfstate']
```
**One state file per environment** limits the blast radius: a broken dev apply can't touch prod's state, and the prod state can have stricter access (only the prod deploy role can read or write `prod/`).

Two common layouts:
| Layout | How | Trade-off |
|---|---|---|
| **Directory per environment** (used here) | `envs/dev`, `envs/prod` each call the module, own backend key | Explicit and easy to review; small duplication in each env file |
| **Terraform workspaces** | One directory, `terraform workspace select prod`, `terraform.workspace` in code | Less code, but easy to apply to the wrong workspace and hard to give envs different providers/accounts |
| Terragrunt / HCP Terraform / Spacelift | Wrappers that generate backends and orchestrate many stacks | Helps at scale (dozens of stacks), extra tool to learn |

Most teams also put **prod in a separate cloud account / subscription** from dev. Then a mistake in dev credentials physically can't reach prod.

## 3. Validation catches mistakes at plan time
```
$ terraform plan        (env = "staging")
  Error: Invalid value for variable
  env must be dev, test or prod.
```
Cheaper than finding out after apply. For richer rules use `precondition`/`postcondition` blocks, `terraform test` (built-in test framework, `.tftest.hcl` files), and policy-as-code in CI: OPA/conftest, Checkov, tfsec/Trivy, Sentinel on HCP Terraform (for example "every bucket must have encryption", "no 0.0.0.0/0 ingress").

## 4. Destroy, and why prod must resist it
```
$ terraform destroy   (dev)   ->  Destroy complete! Resources: 8 destroyed.
$ terraform destroy   (prod)  ->  Error: deleting S3 Bucket (foodrun-lake-prod): ... BucketNotEmpty
    buckets left: ['foodrun-tfstate', 'foodrun-lake-prod']
    but the rest of prod is GONE: glue databases [], roles []
```
Two lessons in one output:
1. `force_destroy = false` saved the prod data: S3 refuses to delete a non-empty bucket, and Terraform didn't empty it.
2. **Destroy is not atomic.** It deleted in dependency order and stopped at the first error, so the Glue database and the ETL role were already gone: a partial destroy that would break production jobs. Terraform has no rollback.

Protect critical resources more strongly:
```hcl
resource "aws_s3_bucket" "lake" {
  bucket = local.bucket
  lifecycle {
    prevent_destroy = true      # any plan that would destroy it fails
  }
}
```
Plus: no `destroy` permission for the prod pipeline role, approval on every prod apply (lesson 08), S3 versioning/Object Lock and backups for data, and deletion protection where the service offers it (RDS, Redshift, Azure resource locks).

## 5. The Azure version ⚠️ NOT RUN
The roadmap item says "create a storage account / S3 bucket and a Databricks workspace". The AWS side ran above; the Azure side looks like this with the `azurerm` provider (needs a real subscription; ⚠️ VERIFY argument names against the current provider docs):
```hcl
terraform {
  required_providers {
    azurerm    = { source = "hashicorp/azurerm", version = "~> 4.0" }
    databricks = { source = "databricks/databricks", version = "~> 1.0" }
  }
  backend "azurerm" {
    resource_group_name  = "rg-foodrun-tfstate"
    storage_account_name = "stfoodruntfstate"
    container_name       = "tfstate"
    key                  = "dev.terraform.tfstate"
    use_azuread_auth     = true                    # no storage keys; locking via blob lease
  }
}
provider "azurerm" { features {} }

resource "azurerm_resource_group" "data" {
  name     = "rg-foodrun-data-dev"
  location = "centralindia"
}

resource "azurerm_storage_account" "lake" {
  name                            = "stfoodrunlakedev"       # globally unique, 3-24 lowercase letters/digits
  resource_group_name             = azurerm_resource_group.data.name
  location                        = azurerm_resource_group.data.location
  account_tier                    = "Standard"
  account_replication_type        = "ZRS"
  is_hns_enabled                  = true                     # ADLS Gen2 (Ch 18 lesson 06)
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false                    # Entra ID only
}

resource "azurerm_storage_container" "bronze" {
  name               = "bronze"
  storage_account_id = azurerm_storage_account.lake.id
}

resource "azurerm_databricks_workspace" "this" {
  name                = "dbw-foodrun-dev"
  resource_group_name = azurerm_resource_group.data.name
  location            = azurerm_resource_group.data.location
  sku                 = "premium"                            # needed for Unity Catalog
  # production: custom_parameters { virtual_network_id = ..., no_public_ip = true } (VNet injection)
}

provider "databricks" {
  host = azurerm_databricks_workspace.this.workspace_url
}

resource "databricks_cluster_policy" "etl" {                 # inside the workspace: policies, UC grants, etc.
  name       = "foodrun-etl"
  definition = jsonencode({ "autotermination_minutes" = { type = "fixed", value = 20 } })
}
```
The AWS Databricks equivalent uses `databricks_mws_*` resources at the account level (credentials, storage configuration, networks, workspace). Either way: the workspace and its guardrails in Terraform, jobs in bundles (lesson 05).

## 6. Interview answer
> "I write a module for each platform standard, like a lake bucket with encryption, versioning, lifecycle and a scoped role, and call it from one directory per environment with its own backend key, ideally in separate accounts. Inputs are validated, defaults are safe, and only real differences such as retention and size vary. Prod resources holding data have prevent_destroy and no force_destroy, and the pipeline role can't destroy them, because destroy is not transactional: I've seen it stop half way and leave a partial environment. Policy checks like Checkov or OPA run on the plan in CI."

---

**Next:** [08: Environment Strategy: dev → test → prod](08-environment-strategy.md)
