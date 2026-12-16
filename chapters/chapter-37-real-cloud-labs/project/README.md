# Chapter 37 project: one FoodRun pipeline on five real platforms

The same raw data, the same rules, five platforms:

| Folder | Platform | Ingest | Transform | Orchestrate | Budget guard |
|---|---|---|---|---|---|
| `aws/` | AWS | S3 (JSON lines) | Glue 5.1 job (silver) + Athena Iceberg (gold) | Step Functions (+ EventBridge Scheduler, disabled) | AWS Budgets |
| `azure/` | Azure + Fabric trial | ADLS Gen2 + Data Factory (JSON to Parquet) | Fabric Warehouse T-SQL | ADF pipeline | Cost Management budget |
| `gcp/` | Google Cloud | GCS + BigQuery external tables | BigQuery SQL | Workflows (+ Cloud Scheduler, paused) | Billing budget |
| `databricks/` | Databricks Free Edition | Auto Loader (`read_files`) on a UC volume | Lakeflow declarative pipeline | Lakeflow job (paused) | free (fair-use quota) |
| `snowflake/` | Snowflake trial | internal stage + `COPY INTO` | dynamic tables | `TARGET_LAG` | resource monitor (can suspend) |

## Run everything that works without an account

```bash
./run_local.sh          # about 1 minute after the first install
```

What it proves, with real output from this repo:

```text
=== 2. five dialects vs the reference
all platforms match the reference
=== 3. the common-mistakes file must FAIL
3 mismatches
=== 4. Glue job, locally
silver rows=21000 rejected=0 run_date=all
=== 7. guard rails
0 missing guard rails
=== 10. solutions
6/6 solutions passed
=== 11. tests
28 passed
=== 12. terraform fmt + validate
Success! The configuration is valid.   (aws, azure, gcp)
```

## What each tool does

| File | What it checks or makes |
|---|---|
| `common/generate_data.py` | 21,000 orders, 61,679 events in 8 `dt=` folders, with duplicates and late events |
| `common/reference.py` | the correct answer (DuckDB) that every platform must equal |
| `tools/check_sql.py` | transpiles each platform's SQL to DuckDB with sqlglot and compares results |
| `tools/check_guardrails.py` | budget, expiry, caps, paused schedules, no public storage, teardown, no secrets |
| `tools/cost_estimator.py` + `tools/prices.yaml` | lab cost per platform and the cost of forgetting things; every price has a source |
| `tools/lint_iam.py` | wildcard actions/resources, `iam:PassRole` on `*`, `NotAction` |
| `tools/tf_check.sh` | `terraform fmt -check` + `validate` for the three Terraform modules |
| `aws/scripts/foodrun_aws.py` | budget, deploy, upload, tables, run, verify, audit, teardown with boto3 (tested on moto) |
| `azure/scripts/foodrun_azure.sh`, `gcp/scripts/foodrun_gcp.sh` | the same steps with `az` / `gcloud` + `bq` |
| `mini_project/foodrun_multicloud_report.py` | one readiness report: logic, dialects, guard rails, cost, evidence checklist |

## What is NOT RUN here

No cloud account was used to write this chapter. Everything that talks to a real cloud
(`terraform apply`, the deploy scripts, Glue on AWS, ADF, BigQuery, the Databricks bundle,
Snowflake) is marked **NOT RUN here** in the lessons. The AWS Terraform was applied against
moto server (a local AWS fake): 15 resources and the budget were created; moto could not create the
Step Functions state machine (`ValidateStateMachineDefinition` is not implemented in moto).
The lessons tell you what to capture when you do the real run.

## Order to do the real labs

1. Lesson 01: accounts, MFA, budgets, a teardown habit. Do this before anything else.
2. Databricks Free Edition (lesson 05) and BigQuery (lesson 04): free or nearly free.
3. AWS (lesson 02): about $0.03 a run.
4. Snowflake trial (lesson 06) and Azure + Fabric trial (lesson 03): trials expire, so do these in one sitting each.
