# 02: AWS: S3, Glue, Athena and Step Functions

> The classic AWS serverless lake: files in S3, a Spark job for the heavy step, SQL for the rest, a state machine to run it in order. About $0.03 a run.

## The pipeline

```text
data/raw ──upload──> s3://foodrun-lab-<acct>-<region>/raw/order_events/dt=YYYY-MM-DD/*.jsonl
                                       │
              Step Functions "foodrun-pipeline"
                 1. Glue job foodrun-silver (Glue 5.1, 2 x G.1X, Flex)
                    raw JSON ──> silver/orders/order_date=.../*.parquet
                 2. Athena: DELETE + INSERT into foodrun_gold.daily_city      (Iceberg)
                 3. Athena: DELETE + INSERT into foodrun_gold.top_restaurants (Iceberg)
                 4. Athena: SELECT count(*)  ──>  Choice: 0 rows? ──> Fail "GoldEmpty"
```

| Piece | File | Guard rail |
|---|---|---|
| Bucket | [terraform/s3.tf](project/aws/terraform/s3.tf) | public access blocked, SSE-S3, everything expires in 30 days, Athena results in 3 |
| Glue job | [glue/foodrun_silver_job.py](project/aws/glue/foodrun_silver_job.py), [terraform/glue_athena.tf](project/aws/terraform/glue_athena.tf) | 2 workers, Flex, 15 min timeout, 0 retries |
| Athena | [athena/01_raw_tables.sql](project/aws/athena/01_raw_tables.sql), [02_silver_gold.sql](project/aws/athena/02_silver_gold.sql), [03_gold_refresh.sql](project/aws/athena/03_gold_refresh.sql) | workgroup with a 1 GB per-query scan cap, results location enforced |
| State machine | [stepfunctions/build_asl.py](project/aws/stepfunctions/build_asl.py) → `pipeline.asl.json` | every task has Retry + Catch, 1 h overall timeout, empty-gold gate |
| Schedule | `aws_scheduler_schedule.daily` | created **DISABLED** |
| IAM | [terraform/iam.tf](project/aws/terraform/iam.tf), [iam/*.json](project/aws/iam/) | per-prefix S3 access, no wildcards (lint clean) |
| Budget | [terraform/budget.tf](project/aws/terraform/budget.tf) | $5/month, 3 alerts |
| Optional Redshift | [terraform/redshift.tf](project/aws/terraform/redshift.tf) | off by default; 4 RPU base, daily usage limit of 2 RPU-hours that deactivates |

## Step 1: test everything locally first

The Glue job runs on plain PySpark with `--local`. Same transform code, no DPU billed:

```bash
python aws/glue/foodrun_silver_job.py --RAW_PATH data/raw --SILVER_PATH data/out/silver/orders --local
# silver rows=21000 rejected=0 run_date=all
```

Glue 5.1 runs Spark 3.5.6 and Python 3.11 ([release note](https://aws.amazon.com/about-aws/whats-new/2025/11/aws-glue-5-1)). The local run used PySpark 4.0.1. The job only uses DataFrame APIs that exist in both, and that is a rule worth keeping: if your local Spark is newer than the cloud's, avoid new APIs or pin the older version.

Three choices in the job matter in interviews:

1. **Explicit schema** (`EVENT_SCHEMA`). Inferring a schema from a landing zone means one bad file changes your table's types.
2. **Bad rows go to `rejects/`**, they do not crash the job and they are not silently dropped. The test `test_glue_rejects_bad_rows` feeds a `teleported` status and a negative amount: 2 rejected, 1 kept.
3. **Business date = placed date.** The dedup keeps the latest event per order by `event_ts`, not by arrival folder.

## Step 2: Athena tables without crawlers

[01_raw_tables.sql](project/aws/athena/01_raw_tables.sql) uses **partition projection**:

```sql
'projection.enabled'        = 'true',
'projection.dt.type'        = 'date',
'projection.dt.range'       = '2026-12-01,NOW',
'storage.location.template' = 's3://${BUCKET}/raw/order_events/dt=${dt}/'
```

Athena works out the partition folders from the `WHERE dt = ...` filter. No Glue crawler (which bills per DPU-hour) and no `MSCK REPAIR TABLE` after each new folder.

Gold tables are **Apache Iceberg**:

```sql
CREATE TABLE IF NOT EXISTS foodrun_gold.daily_city (...)
LOCATION 's3://${BUCKET}/gold/daily_city/'
TBLPROPERTIES ('table_type' = 'ICEBERG', 'format' = 'parquet');
```

Why not plain Parquet CTAS? A CTAS fails if its S3 folder is not empty, so a daily re-run needs something to delete the folder first. With Iceberg, each run does `DELETE FROM` + `INSERT INTO` ([03_gold_refresh.sql](project/aws/athena/03_gold_refresh.sql)), and a re-run gives the same answer. The CTAS version stays in [02_silver_gold.sql](project/aws/athena/02_silver_gold.sql) because it is the version `check_sql.py` verifies, and because it is how you would do a one-off. A test (`test_gold_refresh_sql_matches_checked_logic`) parses both with sqlglot and fails if the two SELECTs drift apart.

## Step 3: the state machine is generated, not hand-written

`build_asl.py` reads the `-- @step` blocks of `03_gold_refresh.sql` and writes `pipeline.asl.json`:

```text
wrote pipeline.asl.json: 11 states
RunGlueSilver → DeleteDailyCity → InsertDailyCity → DeleteTopRestaurants → InsertTopRestaurants
→ CountGoldRows → GetRowCount → GoldNotEmpty → (PipelineSucceeded | GoldIsEmpty), any failure → PipelineFailed
```

- `glue:startJobRun.sync` and `athena:startQueryExecution.sync` make Step Functions **wait** for the job/query to finish. Without `.sync` it starts the job and moves on immediately.
- The `GoldNotEmpty` Choice state exists because "succeeded but wrote zero rows" is the most common silent failure (Ch 23 Part 2, scenario 12).
- Terraform fills `${GlueJobName}`, `${WorkGroup}` and `${Bucket}` with `templatefile`.

## Step 4: deploy, run, verify, tear down (NOT RUN here)

```bash
export AWS_PROFILE=foodrun-lab AWS_REGION=ap-south-1
cd aws/terraform
terraform init
terraform apply -target=aws_budgets_budget.lab -var alert_email=you@example.com   # budget first
terraform apply -var alert_email=you@example.com
cd ../..
python aws/scripts/foodrun_aws.py upload
python aws/scripts/foodrun_aws.py tables
python aws/scripts/foodrun_aws.py run
python aws/scripts/foodrun_aws.py verify      # Athena gold vs common/reference.py
(cd aws/terraform && terraform destroy -var alert_email=you@example.com)
python aws/scripts/foodrun_aws.py audit       # must print: audit: 0 FoodRun resources
```

`foodrun_aws.py` can also do the deploy and teardown itself with boto3 (`deploy`, `teardown`). Use it when Terraform state is lost: it finds resources by name.

**What did run:** `terraform validate` passes with AWS provider 6.75. The module was also applied against moto server (a local AWS fake): the bucket and its settings, 3 Glue databases, the Glue job, the Athena workgroup, IAM roles and policies, and the budget were all created. Moto could not create the state machine (`ValidateStateMachineDefinition` is not implemented), so the state machine and the schedule that starts it were only checked by the tests on their structure. The boto3 script's full deploy → upload → audit (9) → teardown → audit (0) cycle passes on moto in `tests/test_aws.py`.

**What to expect on a real account** (from the services' documented behaviour, not measured here):
- The Glue job's first start can take a minute or two (Flex starts when capacity is free). You pay for at least 1 minute.
- Athena's first query in a new workgroup fails if the results location is wrong; the workgroup here enforces it.
- The usual first error is IAM: `AccessDenied` on `s3:GetObject` for `code/foodrun_silver_job.py`, or Athena unable to write to `athena-results/`. Read the error's action and resource, then add exactly that to the policy. Do not reach for `s3:*`.

## Optional: Redshift Serverless

`terraform apply -var enable_redshift=true` adds a namespace and a workgroup with **4 RPU base capacity** (the smallest option, where available) and a daily usage limit of 2 RPU-hours that **deactivates** the workgroup when reached. Redshift Serverless bills per RPU-second while queries run, with a **60-second minimum per query** ([billing docs](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-billing-on-demand.html)). The admin password is managed in Secrets Manager (`manage_admin_password = true`), so it never appears in code.

Load gold into it with `COPY` from the Iceberg/Parquet files, or query the Glue catalog directly with an external schema:

```sql
CREATE EXTERNAL SCHEMA foodrun_gold FROM DATA CATALOG DATABASE 'foodrun_gold'
IAM_ROLE '<foodrun-redshift-role arn>';
SELECT city, SUM(revenue) FROM foodrun_gold.daily_city GROUP BY city;
```

The 60-second minimum is the trap: a dashboard that sends a tiny query every 5 minutes bills a full minute each time. Lesson 07 works out what that costs.

## News to know (December 2026)
AWS previewed a **DuckDB-based engine for Athena** at re:Invent 2026: billed per DPU-hour (preview $0.35, per millisecond, 100 ms minimum) instead of per TB scanned, with the per-query bytes-scanned cutoff **not enforced** (you cap DPUs instead). It is a preview in a few regions. This lab uses engine v3 and its $5/TB pricing ([summary](https://builder.aws.com/content/3MzZV5vzbi3vaPGG4Ey1dfZQIKr/amazon-athena-now-runs-on-duck-db-x-faster-millisecond-dpu-billingand-catches-before-you-switch)).

## Interview angle
- "Glue or Athena for a transform?" Glue (Spark) for wide shuffles over all events, complex code or Python libraries. Athena for SQL over modest data where per-TB pricing is cheaper than starting a cluster.
- "How do you avoid crawlers?" Partition projection, or write partitions to the catalog from the job.
- "How do you make an Athena-based gold layer re-runnable?" Iceberg tables with DELETE/INSERT or MERGE, not CTAS into a fixed folder.

## Practice
1. Change `GoldNotEmpty` to also fail when the row count is below 30 (7 days × 5 cities = 35 expected). Rebuild the ASL.
2. Add `--conf spark.sql.sources.partitionOverwriteMode=dynamic` to the job and change it to rebuild only the last 3 order dates. What breaks if a late event arrives for day 1?
3. Run `python tools/lint_iam.py fixtures/bad_policy.json` and rewrite each statement until it passes.

---

**Next:** [03: Azure: ADLS Gen2, Data Factory and a Fabric Warehouse](03-azure-adls-adf-fabric.md)
