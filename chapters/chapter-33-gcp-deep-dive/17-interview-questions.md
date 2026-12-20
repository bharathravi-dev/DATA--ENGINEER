# 17: Interview Questions

> Google Cloud data engineering questions, including the ones behind the Professional Data Engineer certification. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Platform and storage (Q1–Q6)

**Q1 🟢 How is a GCP organisation structured, and where does billing happen?** *(01)*
Organization → folders → projects → resources. Projects own billing, APIs and quotas; IAM is inherited downward. In BigQuery, the project that runs a query pays for it, wherever the data lives.

**Q2 🟢 What two permissions does someone need to query a BigQuery table?** *(01)*
Read access on the data (`bigquery.dataViewer` on the dataset or table) and the right to run jobs in some project (`bigquery.jobUser`). Missing the second gives "bigquery.jobs.create denied".

**Q3 🟢 Cloud Storage classes and when to use each?** *(02)*
Standard (hot), Nearline (≈monthly, 30-day minimum), Coldline (≈quarterly, 90 days), Archive (yearly, 365 days). Colder = cheaper to store, more to read, with minimum durations. Lifecycle rules or Autoclass move objects automatically.

**Q4 🟡 How do you make file landing in GCS idempotent?** *(02)*
Deterministic object names (date + batch number), so a rerun overwrites instead of adding; or preconditions (`if_generation_match=0`) so a second write fails with 412. Never name files with the current time or a random UUID if reruns must be safe.

**Q5 🟡 What does a service account key risk, and what do you use instead?** *(01, 11)*
A leaked key is a long-lived credential anyone can use. Use attached service accounts on GCP compute, Workload Identity Federation for CI and other clouds, and short-lived impersonation for people.

**Q6 🟡 Why must the bucket, dataset and Dataflow job be in the same region?** *(01)*
BigQuery can't join across locations, cross-region traffic costs money and adds latency, and data-residency rules may require a region.

## B. BigQuery (Q7–Q18)

**Q7 🟢 Describe BigQuery's architecture.** *(03)*
Columnar storage (Capacitor on Colossus) separate from compute (slots scheduled by Dremel), with an in-memory shuffle tier and a fast network. Serverless: no clusters; you pay per bytes processed (on-demand) or per slot-hour (editions).

**Q8 🟢 Partitioning vs clustering?** *(03)*
Partitioning splits a table by a date/timestamp or integer column (or ingestion time), pruned before the query runs and shown in the dry run; up to 10,000 partitions. Clustering sorts data within partitions by up to 4 columns, pruned at run time. Partition by the main date filter, cluster by the next filters and join keys.

**Q9 🟢 Does `LIMIT` reduce cost?** *(05)*
No. On-demand bills the columns read in the partitions scanned; LIMIT only cuts the rows returned. Lab 04: `SELECT *` and `SELECT * LIMIT 10` both billed 429 MB.

**Q10 🟡 Why does BigQuery like nested and repeated fields?** *(04)*
An order with its items as `ARRAY<STRUCT>` needs no join at query time, and storage is columnar so unused nested fields aren't read. Use `UNNEST` to flatten, correlated subqueries to compute per-row values, and LEFT JOIN UNNEST to keep rows with empty arrays.

**Q11 🟡 Write an idempotent upsert in BigQuery.** *(04)*
`MERGE target USING (source deduped with QUALIFY ROW_NUMBER() ... = 1) ON key WHEN MATCHED AND s.ts > t.ts THEN UPDATE ... WHEN NOT MATCHED THEN INSERT ...`, with a partition filter on the target. Lab 03: rerun left 3 rows.

**Q12 🟡 On-demand or editions?** *(03, 05)*
On-demand ($6.25/TiB, 1 TiB free monthly) for small, spiky or unknown workloads. Editions (slot-hours with autoscaling and commitments) for steady heavy use, predictable bills and workload isolation. Lab 04: a 100-slot Enterprise baseline costs about the same as 700 TiB of on-demand scanning a month.

**Q13 🟡 How do you stop runaway BigQuery costs?** *(05)*
`require_partition_filter`, `maximum_bytes_billed`, custom per-user/project quotas, dry runs in CI, materialized views and BI Engine for repeated queries, `INFORMATION_SCHEMA.JOBS` + billing export to find top spenders, budgets with alerts, reservations for predictable spend.

**Q14 🟡 A query's dry run says 2 TB but it billed 400 GB. Why?** *(05)*
Cluster pruning happens at run time and isn't in the estimate. (Or the result came from the cache, which is free.)

**Q15 🟡 How do you get data into BigQuery, and what does each cost?** *(06)*
Load jobs (free, minutes), Storage Write API (per GiB, seconds, exactly-once with committed streams), Pub/Sub BigQuery subscriptions, Dataflow, Datastream for CDC, Data Transfer Service, or external/BigLake tables (no load, pay per query).

**Q16 🟡 How do you reload one day idempotently?** *(06)*
Load or write to the partition decorator (`table$20261201`) with `WRITE_TRUNCATE`, or `DELETE` the day + `INSERT` in one transaction, or MERGE on the business key.

**Q17 🔴 Explain BigQuery storage billing traps.** *(03)*
Logical vs physical billing per dataset (physical includes time travel, often cheaper when compression is good). Tables untouched for 90 days drop to long-term price; rewriting the whole table daily resets it, appending partitions doesn't. Time travel (2–7 days) and fail-safe (7 days) keep changed data.

**Q18 🔴 Materialized view vs scheduled table vs BI Engine?** *(05)*
Materialized views: incrementally maintained aggregates on base tables, automatic query rewrite, limited SQL. Scheduled tables (Dataform/dbt): any SQL, you control freshness. BI Engine: in-memory acceleration for dashboard queries. Often all three: models for logic, MVs for hot aggregates, BI Engine for the dashboard.

## C. Pub/Sub and Dataflow (Q19–Q27)

**Q19 🟢 Topic vs subscription?** *(07)*
Publishers write to a topic; each subscription gets every message and tracks its own acks. Two teams = two subscriptions (fan-out); two workers on one subscription share the load.

**Q20 🟡 What delivery guarantee does Pub/Sub give, and what does that mean for consumers?** *(07)*
At-least-once by default (lab 05: an unacked message came back 5 times). Exactly-once delivery is a pull-subscription option within a region, but publishers can still duplicate on retry. Consumers dedupe on an event id and write idempotently.

**Q21 🟡 How do ordering keys work and what do they cost?** *(07)*
Messages with the same key are delivered in publish order; the next batch for a key waits until the previous one is acked. Throughput per key is limited, so key by entity (order, account), never one global key.

**Q22 🟡 How do you handle poison messages?** *(07)*
A dead-letter topic with `max_delivery_attempts`, an alert on its backlog, and a replay path after a fix. In Dataflow, tag bad records into a side output instead of failing (lab 06).

**Q23 🟡 How do you reprocess yesterday's messages?** *(07)*
Topic retention (up to 31 days) or subscription retention of acked messages (up to 7 days), then seek the subscription to a timestamp or a snapshot. Or replay from the raw copy in GCS/BigQuery, which is why you land raw data.

**Q24 🟢 What is Apache Beam and how does it relate to Dataflow?** *(08)*
Beam is a unified batch/stream programming model (Pipelines, PCollections, PTransforms, windows). Dataflow is a serverless runner for it with autoscaling, dynamic rebalancing, Streaming Engine and exactly-once state.

**Q25 🔴 Explain event time, watermarks, triggers and allowed lateness.** *(08)*
Event time is when it happened; the watermark estimates completeness in event time. Triggers decide when a window emits (on time, early, late). Allowed lateness keeps state for late data; anything later is dropped. Lab 07: 3 ON_TIME, then a LATE pane of 4, and one event dropped; with 10 minutes' lateness, all 5 counted.

**Q26 🟡 Accumulating vs discarding panes?** *(08)*
Accumulating re-emits the running total (the sink upserts); discarding emits only new elements since the last pane (the sink adds). Getting this wrong double-counts.

**Q27 🔴 How do you update a running streaming Dataflow job?** *(08)*
Launch with `--update` and the same job name (state is kept if the graph is compatible, with a transform name mapping if steps were renamed), or drain the old job (finish in-flight data) and start a new one. Snapshots let you save state first.

## D. Spark, CDC, orchestration, stores (Q28–Q32)

**Q28 🟡 Dataproc cluster vs Serverless for Apache Spark?** *(09)*
Clusters for long-running or heavily tuned workloads and Hadoop tools; ephemeral clusters for per-job settings; serverless batches for most new Spark jobs (no cluster to size, pay while running). Keep data in GCS so compute is disposable.

**Q29 🟡 How does Datastream do CDC from Postgres, and what can go wrong?** *(09)*
Logical replication with a publication and replication slot; backfill then changes; writes upserts to BigQuery or files to GCS. If the stream stops, the slot holds WAL and the source disk grows; monitor stream status and slot lag.

**Q30 🟡 Composer, Workflows or Scheduler?** *(10)*
Composer (Airflow) for many dependent tasks, backfills and retries across systems; Workflows for a few API calls in sequence; Scheduler for a single cron trigger. Dataform or dbt for the SQL DAG inside BigQuery.

**Q31 🔴 Design a Bigtable row key for latest events per user, and explain hotspotting.** *(12)*
`user#<id>#<MAX - ts>`: one prefix scan returns newest first. Keys starting with a timestamp or sequential id send all current writes to one tablet (lab 08: 100% to one of 4); lead with a high-cardinality id or a salt.

**Q32 🟡 Bigtable, Spanner, AlloyDB or BigQuery?** *(12)*
Bigtable: massive key/range lookups and writes at ms latency. Spanner: relational, strongly consistent, globally scalable. AlloyDB/Cloud SQL: Postgres/MySQL apps. BigQuery: analytics scans, not per-request lookups.

## E. Governance and design (Q33–Q35)

**Q33 🟡 How do you restrict rows and columns in BigQuery?** *(11)*
Row access policies (filters per group), policy tags with fine-grained reader roles and dynamic masking for columns, authorized views/datasets for curated exposure. Plus VPC Service Controls to stop data leaving the perimeter.

**Q34 🔴 Design a near-real-time analytics platform on GCP for FoodRun.** *(06–10)*
Orders: Datastream from AlloyDB into BigQuery `raw`. Events: Pub/Sub → BigQuery subscription (raw) and Dataflow for windowed features into Bigtable. Transform: Dataform/dbt incremental models on partitioned/clustered tables, run by Composer with quality checks (Dataplex scans or tests) gating publish. Serve: Looker on marts with BI Engine; features from Bigtable. Govern: projects per env, IAM groups, policy tags, VPC-SC, lineage. Cost: on-demand to start, editions reservation for ETL once steady.

**Q35 🔴 GCP vs AWS vs Azure for a new data platform?** *(01)*
GCP: BigQuery's serverless warehouse and Pub/Sub/Dataflow are its strengths; simple pricing; strong AI integration. AWS: broadest service catalogue, S3 lakehouse with many engines. Azure: Microsoft shop, Fabric/Power BI, Entra ID. Choose by existing cloud, team skills, warehouse fit and data gravity; say the trade-off.

## Rapid fire
| Question | Short answer |
|---|---|
| On-demand price? | $6.25 per TiB, first 1 TiB/month free |
| Max clustering columns? | 4 |
| Max partitions per table? | 10,000 |
| Time travel window? | 2–7 days (default 7), then 7 days fail-safe |
| Long-term storage after? | 90 days without modification |
| Pub/Sub max ack deadline? | 600 seconds |
| DLQ delivery attempts range? | 5–100 |
| Batch load cost? | Free (shared slots) |

---

**Next:** [18: Practice Plan and Checklist](18-practice-plan-and-checklist.md)
