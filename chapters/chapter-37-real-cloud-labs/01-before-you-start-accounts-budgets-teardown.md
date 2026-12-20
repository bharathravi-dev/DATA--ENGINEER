# 01: Before You Start: Accounts, Budgets and the Teardown Habit

> Do this lesson completely before you create a single bucket. Every real-cloud horror story ("I owe $3,000 for a lab") comes from skipping one of these steps.

## 1. What is free, and for how long (checked 2026-12-16)

| Platform | New-account offer | Expires | What this chapter costs |
|---|---|---|---|
| AWS | Up to **$200 credits** and a **6-month free plan** (since July 2025) | 6 months, or when credits run out | about $0.03 a run |
| Azure | **$200 credit for 30 days**, plus 12 months of some free services | 30 days | about $0.08 a run (ADF), storage cents |
| Microsoft Fabric | **60-day trial capacity** (F4 or F64, 1 TB OneLake). Your tenant must allow trials. | 60 days | $0 |
| Google Cloud | **$300 credit for 90 days**. Always free: BigQuery 1 TiB queries + 10 GiB storage a month, 5,000 Workflows steps | credit: 90 days | $0 (inside the free tier) |
| Databricks | **Free Edition**: serverless only, one 2X-Small SQL warehouse, 5 concurrent job tasks, one active pipeline per type, daily fair-use quota. Not for commercial use. | no expiry | $0 |
| Snowflake | **30-day trial** with a free usage balance (the amount shows in the account) | 30 days or when the balance is used | a few credits |

Sources: [AWS](https://aws.amazon.com/about-aws/whats-new/2025/07/aws-free-tier-credits-month-free-plan), [Azure](https://azure.microsoft.com/pricing/free-trial-faq/), [Fabric](https://learn.microsoft.com/fabric/fundamentals/fabric-trial), [GCP](https://docs.cloud.google.com/free), [Databricks](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations), [Snowflake](https://docs.snowflake.com/en/user-guide/admin-trial-account). Offers change: re-read them on the day you sign up.

**Plan the order around the clocks.** Free Edition and the BigQuery free tier never expire, so learn there first. Azure's 30 days and Snowflake's 30 days start at sign-up, so sign up only on the day you will do that lesson.

## 2. Secure the account in the first 10 minutes

| Step | AWS | Azure | GCP | Why |
|---|---|---|---|---|
| MFA on the root / owner login | Root user MFA | Entra ID MFA (security defaults) | 2-Step Verification | A leaked password then is not enough |
| Never use the root user day to day | Create an IAM Identity Center user with a permission set | Use your user, not the tenant's global admin, for daily work | Use your Google account with Owner only on the lab project | Root cannot be limited |
| **No long-lived access keys** | `aws configure sso`, then `AWS_PROFILE=foodrun-lab` | `az login` | `gcloud auth login` + `application-default login` | Keys in a repo are found by bots within minutes |
| One place for the lab | One account (or an AWS Organizations member account) | One resource group `rg-foodrun-lab` | One project `foodrun-lab-<you>` | Teardown = delete one thing |

Databricks Free Edition: sign in with Google, Microsoft or email; turn on MFA where offered. Snowflake trial: enrol MFA for the first user (Snowsight prompts you), and create the `FOODRUN_ENGINEER` role in [snowflake/01_setup_and_load.sql](project/snowflake/01_setup_and_load.sql) instead of working as `ACCOUNTADMIN`.

## 3. Budgets FIRST, and know what they can and cannot do

| Platform | Tool in this repo | Can it stop spend? |
|---|---|---|
| AWS | `aws_budgets_budget` in [aws/terraform/budget.tf](project/aws/terraform/budget.tf), or `foodrun_aws.py budget` | **No.** It emails at 50%, 80% (actual) and 100% (forecast). Budget actions can apply a deny policy, but that is setup work most labs skip. |
| Azure | `azurerm_consumption_budget_resource_group` in [azure/terraform/main.tf](project/azure/terraform/main.tf) | **No.** Emails only. A trial or free-credit subscription does stop when the credit is gone, but a pay-as-you-go one does not. |
| GCP | `google_billing_budget` in [gcp/terraform/main.tf](project/gcp/terraform/main.tf) | **No.** Emails billing admins. Auto-disabling billing needs a Pub/Sub topic plus a Cloud Run function. |
| Snowflake | `RESOURCE MONITOR ... ON 100 PERCENT DO SUSPEND` | **Yes.** It suspends the warehouse. The only one of the five that can actually stop compute. |
| Databricks Free Edition | none needed | Free Edition cannot bill. The fair-use quota stops compute for the day. |

The AWS script refuses to create a budget without an email address:

```bash
export FOODRUN_ALERT_EMAIL=you@example.com     # never commit your real address
python aws/scripts/foodrun_aws.py budget
# budget foodrun-lab-monthly: $5.00/month, alerts at 50%, 80% actual and 100% forecast
```

(Output from the moto test run. On a real account the first alert can take up to a day to be possible, because billing data lags by hours.)

> **Budgets warn. Teardown stops spending.** Billing data is several hours behind, so a budget email can arrive after the money is already spent.

## 4. Region, tags and names

- **Region:** the labs default to Mumbai (`ap-south-1`), Central India (`centralindia`) and `asia-south1`. Any region works. Use one region per platform for the whole lab, because resources in a region you forgot about are the ones you will not delete. Note: the GCS always-free 5 GB applies only to some US regions; this lab's storage is tiny either way.
- **Tags/labels on everything:** `project=foodrun-lab`, `owner`, `ttl=teardown-same-day`. AWS Terraform adds them with `default_tags`, GCP with `default_labels`. Tags let you find leftovers with one filter.
- **Predictable names:** `foodrun-lab-<account>-<region>` for the bucket, `foodrun-*` for everything else. The audit commands search by these prefixes.

## 5. The teardown habit

Every session ends with the same three commands, whatever the platform:

```bash
<teardown>      # terraform destroy, bundle destroy, 04_teardown.sql
<audit>         # must print "audit: 0 FoodRun resources" / "nothing left"
<check bill>    # tomorrow: cost by service for yesterday
```

The AWS audit, from the moto test run (deploy → upload → audit → teardown → audit):

```text
LEFT: s3 bucket foodrun-lab-123456789012-ap-south-1
LEFT: glue database foodrun_raw
...
LEFT: iam role foodrun-sfn-role
audit: 9 FoodRun resources in ap-south-1
teardown done (the budget is kept on purpose: it costs nothing and keeps watching)
audit: 0 FoodRun resources in ap-south-1
```

Things teardown must not forget:

| Leftover | Why it is dangerous |
|---|---|
| A NAT gateway | Bills per hour even with zero traffic. This lab creates no VPC on purpose. |
| A scheduled trigger | Runs the pipeline daily, forever. Every schedule here is created **disabled/paused**. |
| A Snowflake dynamic table with a short `TARGET_LAG` | Keeps the warehouse awake. See lesson 06. |
| A Composer environment, Fabric paid capacity or an all-purpose cluster | Bills per hour while it exists. Lesson 07 puts numbers on it. |
| Terraform state on your laptop | Not a cost, but if you lose it, Terraform cannot destroy. That is why each platform also has a script that finds resources by name. |

## 6. Check your guard rails before you deploy

```bash
python tools/check_guardrails.py
```

```text
| platform | budget | expiry | timeout | paused | no_public | teardown | no_secrets |
|---|---|---|---|---|---|---|---|
| aws | ok | ok | ok | ok | ok | ok | ok |
| azure | ok | ok | ok | ok | ok | ok | ok |
| gcp | ok | ok | ok | ok | ok | ok | ok |
| databricks | ok | ok | ok | ok | ok | ok | ok |
| snowflake | ok | ok | ok | ok | ok | ok | ok |

0 missing guard rails
```

The first run of this checker found one problem: a Snowflake comment that mentioned `TARGET_LAG = '1 minute'` made the "paused" rule fail. The fix was to strip SQL comments before checking. That is a typical static-check lesson: decide whether comments count.

## Interview angle
- "How do you keep a sandbox account from running up a bill?" Budgets with alerts, no long-lived keys, everything in one resource group/project, schedules off by default, data expiry, query byte caps, and a scripted teardown with an audit. Know that only Snowflake's resource monitor actually suspends compute.
- "Your budget alert fired at 3 a.m. What do you do?" Look at cost by service and by tag for the last day, find the resource that bills per hour, stop it, then find out why the teardown missed it and add it to the audit.

## Practice
1. Write down, for each platform, the date your free offer ends.
2. Sign up for Databricks Free Edition and Google Cloud only (the two that do not run out quickly).
3. Run `check_guardrails.py`, then delete the `budget.tf` file in a copy of the project and run it again. What does it report?

---

**Next:** [02: AWS: S3, Glue, Athena and Step Functions](02-aws-s3-glue-athena-step-functions.md)
