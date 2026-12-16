# Real Google Cloud versions (not run here)

These files need a Google Cloud project with billing. The free trial ($300 credit for new accounts)
plus the BigQuery free tier (1 TiB of queries and 10 GiB of storage a month) covers everything
here if you clean up afterwards. They follow current documentation but were **not executed** in
this course's environment, which has no Google Cloud account.

| File | Lesson | What it does |
|---|---|---|
| 00_setup.sh | 01, 02, 11 | Project config, APIs, bucket with lifecycle, datasets, topics, service accounts and IAM |
| bigquery.sql | 03–06, 11 | Partitioned + clustered tables, LOAD DATA, MERGE, mart, row access policy, cost queries |
| pubsub_to_bigquery.sh | 06, 07 | A BigQuery subscription (Pub/Sub writes straight into a table) and a dead-letter topic |
| dataflow_run.sh | 08 | Run lab 06's Beam pipeline on Dataflow |
| dataproc_serverless.sh | 09 | Submit a PySpark batch to Serverless for Apache Spark |
| terraform/main.tf | 11 | The same bucket, dataset, topic and service account as code |
| 99_cleanup.sh | | Delete everything this folder created |

Set `PROJECT_ID` and `REGION` (for India, `asia-south1` Mumbai) first:
```bash
export PROJECT_ID=my-foodrun-sandbox REGION=asia-south1
```
