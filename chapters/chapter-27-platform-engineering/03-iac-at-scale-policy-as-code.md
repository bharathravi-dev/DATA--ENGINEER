# 03 · Infrastructure as Code at Scale: Modules and Policy as Code ⭐⭐⭐

> Lab: [lab_03_iac_policy_as_code.py](project/labs/lab_03_iac_policy_as_code.py) · output: [results](project/results/labs/lab_03_iac_policy_as_code.txt) · code: [infra/](project/infra/), [policies/](project/policies/)

Ch 19 lesson on Terraform taught one team writing its own `.tf` files. At 20 teams you need two more things: **shared modules** so every team builds the same safe shape, and **policy as code** so unsafe plans are rejected automatically before `apply`.

## 1. Golden-path modules

[infra/modules/data_product/main.tf](project/infra/modules/data_product/main.tf) is one module that creates everything a data product needs on AWS: an S3 bucket with the four required tags, versioning, a customer-managed KMS key with rotation, server-side encryption with that key, and a public access block. A team writes 8 lines:

```hcl
module "orders_delivered" {
  source         = "../modules/data_product"
  name           = "delivered-orders"
  domain         = "orders"
  env            = "prod"
  owner          = "orders-domain-team"
  classification = "confidential"
}
```

The module validates its inputs (name format, `env` in dev/test/prod) and sets safe defaults (`public_read = false`, `kms_encryption = true`). Version modules (git tags or a private registry) so a breaking change doesn't hit every team at once.

## 2. The plan is data

`terraform plan -out=tfplan && terraform show -json tfplan > plan.json` turns the plan into JSON: every resource to create, change or delete, with its attributes. That JSON is what policies check. The lab plans offline (fake keys, skip flags, creates only):

```
terraform plan: Plan: 13 to add, 0 to change, 0 to destroy.
module.marketing_exports     3 resources: s3_bucket, s3_bucket_public_access_block, s3_bucket_versioning
module.orders_delivered      5 resources: kms_key, s3_bucket, ..._public_access_block, ..._server_side_encryption_configuration, ...
```

`marketing_exports` set `owner = ""`, `public_read = true` and `kms_encryption = false`. The module allowed it because those are variables. **Modules make the right thing easy; policies make the wrong thing impossible.**

## 3. Policy as code with OPA

[terraform.rego](project/policies/terraform.rego) is written in Rego (Open Policy Agent, v1 syntax). Each rule adds a message to a `deny` set:

```rego
deny contains msg if {
	some r in buckets
	some t in required_tags
	not non_empty(r.change.after.tags, t)
	msg := sprintf("%s: tag '%s' is missing or empty", [r.address, t])
}
```

The rules: required tags are non-empty, all four public-access-block settings are true, every bucket has an encryption configuration in the same module, KMS keys rotate, and no plan may delete a prod bucket. CI runs:

```bash
opa eval --fail-defined -d policies/terraform.rego -i plan.json "data.foodrun.terraform.deny[x]"
```

which exits non-zero if any message exists. On the lab plan, 6 violations, all in `marketing_exports`:

```
DENY module.marketing_exports.aws_s3_bucket.this: no KMS encryption configuration (customer-managed key required)
DENY module.marketing_exports.aws_s3_bucket.this: tag 'owner' is missing or empty
DENY module.marketing_exports.aws_s3_bucket_public_access_block.this: block_public_acls must be true ...
```

Policies are code, so they have tests too: `opa test policies/` runs [terraform_test.rego](project/policies/terraform_test.rego) (4/4 pass). [policies.py](project/policies/policies.py) repeats the rules in Python for machines without `opa`, and the tests check both give the same messages.

## 4. Where policy as code runs

| Layer | Tool examples | Catches |
|---|---|---|
| Pull request | OPA/conftest, Checkov, tfsec, Sentinel (Terraform Cloud) | Bad plans before apply |
| Cloud control plane | AWS SCPs, Azure Policy, GCP Organization Policy | Anything created by any route, including the console |
| Data platform | Unity Catalog / Purview policies, cluster policies | Who can read what, which clusters can be created |

Use more than one layer: CI policies give fast feedback; control-plane policies catch what bypasses CI. ⚠️ VERIFY tool names and features; this space changes often.

## 5. Exceptions are code too

Real platforms need exceptions (a public bucket for a static website). Put them in a reviewed allow-list file with an **owner and an expiry date**, not in someone's memory. Lesson 08 builds the exception register.

## Interview angle
"How do you enforce security standards across 30 teams' infrastructure?" Golden-path modules with safe defaults, plans exported as JSON and checked by policy as code (OPA) in CI before apply, policy unit tests, control-plane guardrails as a second layer, and an exception register with owners and expiry dates.

---

**Next:** [04 · The Testing Pyramid for Pipelines, in CI/CD](04-testing-pyramid-for-pipelines.md)
