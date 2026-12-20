# 04: Google Cloud: GCS, BigQuery and Workflows

> BigQuery's always-free tier (1 TiB of queries and 10 GiB of storage a month) covers this whole lab. The trick on GCP is choosing the orchestrator: Cloud Composer bills every hour it exists, Workflows bills per step.

## The pipeline

```text
data/raw ──gcloud storage cp -r──> gs://foodrun-lab-<project>/raw/order_events/dt=.../part-000.jsonl
                                              │
          BigQuery external tables (hive partitioned): foodrun_raw.order_events, foodrun_raw.restaurants
                                              │
          Workflows "foodrun-pipeline" (service account foodrun-pipeline)
             for each statement in 02_silver_gold.sql:  jobs.insert  (maximumBytesBilled = 1 GB, retry 3x)
             SELECT COUNT(*) FROM foodrun_gold.daily_city  ──>  0 rows? raise
                                              │
          foodrun_silver.orders  (PARTITION BY order_date, CLUSTER BY restaurant_id)
          foodrun_gold.daily_city, foodrun_gold.top_restaurants
```

| Piece | File | Guard rail |
|---|---|---|
| APIs, bucket, datasets, service account, IAM | [terraform/main.tf](project/gcp/terraform/main.tf) | public access prevention enforced; objects deleted after 30 days; tables expire after 30 days |
| External tables | [bigquery/01_raw_tables.sql](project/gcp/bigquery/01_raw_tables.sql) | no load jobs, no storage in BigQuery for raw |
| Transform | [bigquery/02_silver_gold.sql](project/gcp/bigquery/02_silver_gold.sql) | checked locally against the reference |
| Orchestration | [workflows/foodrun_pipeline.yaml](project/gcp/workflows/foodrun_pipeline.yaml) | bytes cap on every query; empty-gold gate |
| Schedule | `google_cloud_scheduler_job.daily` | `paused = true` |
| Budget | `google_billing_budget.lab` | 50%, 90% actual, 100% forecast |
| Script | [scripts/foodrun_gcp.sh](project/gcp/scripts/foodrun_gcp.sh) | deploy, upload, tables, run, verify (with a dry run), audit, teardown |

## External tables over the landing zone

```sql
CREATE OR REPLACE EXTERNAL TABLE foodrun_raw.order_events (...)
WITH PARTITION COLUMNS (dt STRING)
OPTIONS (format = 'NEWLINE_DELIMITED_JSON',
         uris = ['gs://${BUCKET}/raw/order_events/*'],
         hive_partition_uri_prefix = 'gs://${BUCKET}/raw/order_events');
```

`WITH PARTITION COLUMNS` turns `dt=2026-12-03` folders into a `dt` column, so `WHERE dt = '2026-12-03'` reads one folder. That is the BigQuery version of Athena's partition projection.

## Partitioned and clustered silver

```sql
CREATE OR REPLACE TABLE foodrun_silver.orders
PARTITION BY order_date
CLUSTER BY restaurant_id
AS SELECT ... FROM foodrun_raw.order_events
WHERE TRUE
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1;
```

Two BigQuery details:
- `QUALIFY` needs a `WHERE`, `GROUP BY` or `HAVING` in the same SELECT, hence the `WHERE TRUE`.
- On-demand queries bill by bytes read from the columns you touch. Partitioning cuts the rows you read; clustering cuts the blocks within each partition. Both only help if queries filter on those columns.

## Workflows, not Composer, for a lab

| | Cloud Composer 3 | Workflows |
|---|---|---|
| What it is | Managed Airflow | Serverless YAML state machine |
| Bills | Every hour the environment exists (DCU-hours, $0.06 each) | Per step; 5,000 internal steps a month free |
| Fits | Many DAGs, Airflow operators, a team that knows Airflow | A handful of API calls in order |
| Lab cost if forgotten for a month | about $259 (assuming 6 DCUs idle; see lesson 07) | $0 |

The workflow calls the BigQuery connector `googleapis.bigquery.v2.jobs.insert` once per statement, with `maximumBytesBilled: "1000000000"` so a mistake fails instead of scanning a terabyte, and retries with backoff on transient errors. Then it counts gold rows and raises if there are none.

The three statements are passed in as an argument, built from the SQL file by splitting on `;` at the end of a line. Terraform does the same split for the scheduler body, and `test_gcp_statement_split_gives_three_statements` checks both produce three.

## Least privilege on GCP

The pipeline's service account gets:
- `roles/bigquery.jobUser` on the project (to run jobs),
- `roles/bigquery.dataEditor` on the three FoodRun **datasets only**,
- `roles/storage.objectViewer` on the **bucket only**.

Not `roles/editor` on the project, which is the common shortcut and the common audit finding.

## Deploy, run, tear down (NOT RUN here)

```bash
gcloud auth login && gcloud auth application-default login
export TF_VAR_project_id=<project> TF_VAR_billing_account=<XXXXXX-XXXXXX-XXXXXX>
./gcp/scripts/foodrun_gcp.sh deploy      # APIs + budget first, then the rest
./gcp/scripts/foodrun_gcp.sh upload
./gcp/scripts/foodrun_gcp.sh tables
./gcp/scripts/foodrun_gcp.sh run
./gcp/scripts/foodrun_gcp.sh verify      # dry run shows bytes first, then the real query
./gcp/scripts/foodrun_gcp.sh teardown    # terraform destroy + audit
# strongest teardown: gcloud projects delete <project>
```

**What did run:** `terraform validate` with google provider 8.12; the Workflows YAML parses and has the expected steps; the BigQuery SQL matches the reference after transpiling. Chapter 33 ran BigQuery-style SQL, Pub/Sub, Bigtable and Beam on emulators. **NOT RUN:** the real project.

**What to expect:**
- `terraform apply` on a fresh project often fails once with "API not enabled" because enabling an API takes a minute. The script applies the APIs first for that reason; re-run if needed.
- The budget needs the **billing account** id and a user with Billing Account Administrator or Costs Manager on it. On a trial account that is you.
- `bq query --dry_run` prints "will process N bytes". Make it a habit before any query on a big table.

## Interview angle
- "How do you control BigQuery cost?" Partition and cluster on the filter columns, select only needed columns, `maximum_bytes_billed` on jobs, dry runs, and capacity (slot) pricing with reservations when on-demand gets expensive and predictable.
- "Composer or Workflows?" Composer when you need Airflow's ecosystem across many DAGs; Workflows (or Cloud Scheduler + Cloud Run jobs) for small, API-shaped pipelines. Composer bills every hour it exists.
- "External table or load?" External for raw landing data you read rarely; load (or BigLake/Iceberg tables) for data you query often, because native storage is faster and supports clustering.

## Practice
1. Change silver to `CREATE TABLE IF NOT EXISTS` + `MERGE` on `order_id`, so a daily run processes only new `dt` folders.
2. Run `bq query --dry_run` on `SELECT * FROM foodrun_silver.orders` and on `SELECT order_id, amount FROM foodrun_silver.orders WHERE order_date = '2026-12-03'`. Compare bytes.
3. Replace the Cloud Scheduler job with an Eventarc trigger that starts the workflow when a new file lands in the bucket.

---

**Next:** [05: Databricks Free Edition: Unity Catalog, Auto Loader and Lakeflow](05-databricks-free-edition-lakeflow.md)
