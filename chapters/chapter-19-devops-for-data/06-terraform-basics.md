# 06: Terraform Basics: Providers, Resources, State

> Infrastructure as code means your buckets, roles and catalogs are defined in reviewed files, created by a tool, and recreated identically in every environment. This lesson uses Terraform against a local AWS emulator to create FoodRun's data lake, then shows state, idempotency, drift and locking.

## What you'll learn
- HCL basics: providers, resources, data sources, variables, outputs, locals
- The workflow: `init → plan → apply`, saved plans
- State: what it is, remote state in S3, locking
- Idempotency and drift detection

**Lab:** [project/labs/lab_06_terraform_basics.py](project/labs/lab_06_terraform_basics.py) · output [results/labs/lab_06_terraform_basics.txt](project/results/labs/lab_06_terraform_basics.txt) · code [project/terraform/](project/terraform/)

Setup: Terraform 1.17.3 with the AWS provider 6.75, pointed at the moto server (Ch 18) through the `aws_endpoint` variable. On real AWS you leave that variable unset and the same code creates real resources. moto stands in well for S3, IAM and Glue, with one gap the lab shows (bucket tags on create). OpenTofu, the open-source fork of Terraform, runs the same code.

---

## 1. Why infrastructure as code
Without it: someone clicks a bucket together in the console, forgets encryption in prod, and nobody can say what changed last Tuesday. With it:
- **Reviewable**: infrastructure changes go through pull requests, with a plan showing exactly what will change.
- **Repeatable**: dev, test and prod come from the same code (lesson 07).
- **Recoverable**: a deleted resource is re-created by the next apply; a region rebuild is a command, not a project.
- **Auditable**: git history says who changed what and why.

Terraform is the most common tool and works on every cloud. Alternatives: OpenTofu (fork, same language), Pulumi (real programming languages), AWS CDK / CloudFormation, Azure Bicep / ARM.

## 2. The language (HCL)
```hcl
terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }   # pin a major version
  }
  backend "s3" {                                              # where state lives (section 4)
    bucket       = "foodrun-tfstate"
    key          = "dev/terraform.tfstate"
    region       = "ap-south-1"
    use_lockfile = true
  }
}

provider "aws" {                                   # a plugin that talks to one API
  region = "ap-south-1"
  default_tags { tags = { project = "foodrun", team = "data-platform" } }
}

variable "raw_retention_days" {                    # input
  type    = number
  default = 30
}

locals {                                           # computed values
  bucket = "${var.name_prefix}-lake-${var.env}"
}

resource "aws_s3_bucket" "lake" {                  # something Terraform creates and owns
  bucket = local.bucket
}

resource "aws_s3_bucket_versioning" "lake" {
  bucket = aws_s3_bucket.lake.id                   # a reference: Terraform orders creation from these
  versioning_configuration { status = "Enabled" }
}

data "aws_iam_policy_document" "etl" { ... }       # read-only lookup or helper; creates nothing

output "bucket_name" { value = aws_s3_bucket.lake.bucket }   # result for humans and other configs
```
- A **resource** address is `TYPE.NAME`, like `aws_s3_bucket.lake`. Inside a module it becomes `module.lake.aws_s3_bucket.lake`.
- **References** build a dependency graph; Terraform creates in dependency order and in parallel where it can. You rarely need `depends_on`.
- In AWS provider v4+, bucket settings are separate resources (`aws_s3_bucket_versioning`, `_public_access_block`, `_server_side_encryption_configuration`, `_lifecycle_configuration`), which is why FoodRun's lake is 8 resources.
- Other constructs you'll see: `count` and `for_each` (many similar resources), `dynamic` blocks, `lifecycle { prevent_destroy, ignore_changes, create_before_destroy }`, `moved` and `import` blocks (refactor and adopt existing resources).

## 3. The workflow
```bash
terraform init      # download providers, configure the backend (once per directory, again after changes)
terraform fmt       # format; CI runs fmt -check
terraform validate  # syntax and types, no API calls
terraform plan -out=tfplan   # compare code with state + reality, write the planned changes to a file
terraform apply tfplan       # apply exactly that plan
terraform output / state list / show
terraform destroy   # delete everything in this state
```
The lab, on the dev environment:
```
$ terraform plan -out=tfplan
    # module.lake.aws_glue_catalog_database.curated will be created
    # module.lake.aws_iam_role.etl will be created
    # module.lake.aws_s3_bucket.lake will be created
    ... (8 resources)
  Plan: 8 to add, 0 to change, 0 to destroy.
$ terraform apply tfplan
  Apply complete! Resources: 8 added, 0 changed, 0 destroyed.
$ terraform output -json lake
  {"bucket_arn":"arn:aws:s3:::foodrun-lake-dev","bucket_name":"foodrun-lake-dev",
   "etl_role_arn":"arn:aws:iam::123456789012:role/foodrun-etl-dev","glue_database":"foodrun_curated_dev"}
```
**Apply a saved plan**, not a fresh `apply`: what was reviewed is what runs. In CI, the plan is posted on the pull request and the apply after merge uses the same plan file or a fresh plan that must match.

Read plan symbols carefully: `+` create, `~` update in place, `-` destroy, `-/+` **destroy and re-create** (replacement). A replacement of a bucket or database is the line in a plan that should stop you.

## 4. State
Terraform keeps a **state file**: a JSON map from each resource address to the real object's ID and attributes. Plan = desired (code) vs recorded (state) vs actual (refresh from the API).
```
$ terraform state list
  module.lake.aws_glue_catalog_database.curated
  module.lake.aws_iam_role.etl
  module.lake.aws_s3_bucket.lake
  ...
  s3://foodrun-tfstate/dev/terraform.tfstate: serial 2, 10 resources, terraform 1.17.3
```
Rules:
- **Remote state** in a shared, versioned, encrypted bucket (S3, Azure Storage container, GCS) or HCP Terraform / Spacelift / env0. Local state on a laptop is lost, can't be shared and can't be locked.
- **The state bucket is bootstrapped separately** ([terraform/bootstrap/](project/terraform/bootstrap/main.tf), with local state, versioning on and public access blocked). It's a chicken-and-egg problem: the bucket can't store its own state before it exists.
- **State contains secrets** (generated passwords, keys, connection strings). Encrypt it, restrict who can read it, never commit `*.tfstate` (the project's `.gitignore` excludes it).
- **Never edit state by hand.** Use `terraform state mv` / `moved` blocks to rename, `import` blocks to adopt an existing resource, `state rm` to stop managing one.

## 5. Idempotency, drift and locking
**Idempotent:** running plan again after an apply should say nothing to do. The lab hit one emulator gap first and says so:
```
Plan: 0 to add, 2 to change, 0 to destroy.     (moto ignores tags sent inside CreateBucket)
$ terraform apply      ->  0 added, 1 changed
$ terraform plan       ->  No changes. Your infrastructure matches the configuration.
```
On real AWS the first plan already shows no changes. A plan that never converges usually means a provider bug, a value the API normalizes (JSON policy whitespace, case), or two tools managing the same thing.

**Drift:** someone changes a resource outside Terraform. The lab suspended versioning directly through the API:
```
$ terraform plan -detailed-exitcode
      ~ status     = "Suspended" -> "Enabled"
  Plan: 0 to add, 1 to change, 0 to destroy.
  plan exit code 2 (2 = changes present)
$ terraform apply -> versioning now: Enabled
```
`-detailed-exitcode` returns 0 (no changes), 1 (error) or 2 (changes). A scheduled CI job running it every night is a cheap drift alarm. Prevent drift by removing console write access in prod (read-only roles for humans, changes only through the pipeline).

**Locking:** two applies on the same state at once can corrupt it. With `use_lockfile = true` (Terraform 1.10+), the S3 backend writes `<key>.tflock` with a conditional PUT; before that, a DynamoDB table was required. The lab simulated a colleague's apply holding the lock:
```
$ terraform plan -lock-timeout=3s
  Error: Error acquiring the state lock
    Operation: OperationTypeApply
    Who:       colleague@laptop
```
`terraform force-unlock <ID>` is only for a lock left by a crashed run, after you've confirmed nobody is running. In CI, the per-environment `concurrency` setting (lesson 04) stops the race before it reaches the lock.

## 6. Interview answer
> "Terraform compares the code with its state and the real APIs and produces a plan; we review the plan in the pull request and apply that saved plan from CI. State lives in a versioned, encrypted S3 bucket bootstrapped separately, one state file per environment, with S3 native locking. Running plan right after apply must show no changes. A nightly `plan -detailed-exitcode` catches drift, and in prod humans don't have console write access. I watch plans for replacements of stateful resources, and I use moved and import blocks rather than hand-editing state."

---

**Next:** [07: Terraform Modules and Environments](07-terraform-modules-environments.md)
