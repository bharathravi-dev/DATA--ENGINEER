# 11: Revision Cheat Sheets (the Night Before)

> One screen per topic: the facts and phrases interviewers expect, with a link to the chapter that explains each. Don't use this to learn a topic. Use it to *refresh* one you already studied.

---

## SQL (Ch 1)
- Logical order: `FROM → JOIN → WHERE → GROUP BY → HAVING → window → SELECT → DISTINCT → ORDER BY → LIMIT`.
- `ROW_NUMBER` (unique) · `RANK` (gaps after ties) · `DENSE_RANK` (no gaps). Dedup = `ROW_NUMBER() … = 1` with a tie-breaker.
- `LEFT JOIN … WHERE right.col = x` turns it into an inner join; put the filter in `ON`.
- `NOT IN` with a NULL in the subquery returns nothing; use `NOT EXISTS`.
- `COUNT(*)` counts rows, `COUNT(col)` skips NULLs. `AVG` ignores NULLs.
- Gaps-and-islands: `date - ROW_NUMBER()`. Running total: `SUM() OVER (ORDER BY … ROWS UNBOUNDED PRECEDING)`.
- Idempotent load = `MERGE` on the business key, or delete-partition-then-insert in one transaction.
- Slow query: read the plan, filter early, index or partition the filter columns, avoid functions on indexed columns, check join cardinality.

## Python (Ch 2)
- Generators for big files (`yield`, line by line); `with` for files and connections.
- Mutable default argument bug: `def f(x=[])`. Use `None`.
- `dict`/`set` lookups are O(1); a list is O(n).
- GIL: threads for I/O (API calls), processes for CPU work.
- Tests with `pytest`, fixtures, parametrize; logging instead of print; type hints; a virtualenv per project.

## Data modeling (Ch 4)
- Declare the **grain** first. Facts: transaction, periodic snapshot, accumulating snapshot, factless.
- Dims: surrogate keys; SCD1 overwrite, SCD2 new row with `valid_from/valid_to/is_current`, SCD3 previous-value column.
- Conformed dimensions are shared across facts. Junk dims hold flags. Bridge tables handle many-to-many.
- Kimball (star, business-process marts) vs Inmon (3NF EDW) vs Data Vault (hubs, links, satellites; auditable, load-friendly) vs OBT (wide, BI-friendly).

## Spark core (Ch 8–9)
- Driver plans; executors run tasks; one task per partition per core.
- Transformations are lazy; actions trigger a job. Wide transformations (groupBy, join, distinct) cause a **shuffle** and a new stage.
- Catalyst (logical → optimised → physical plan) + Tungsten (memory, codegen). Prefer DataFrames and built-ins over UDFs.
- `repartition` (shuffle, can increase partitions) vs `coalesce` (no shuffle, only decreases).
- `cache` only what's reused, and unpersist it after.

## Spark tuning (Ch 11)
- Start in the Spark UI: the slowest stage, then task skew (max vs median), spill, GC.
- Joins: broadcast if small (under about 10–100 MB); sort-merge otherwise. AQE handles skew, coalesces partitions and switches joins at runtime.
- Skew fixes: AQE skew join, salting, isolating hot keys, filtering early.
- Shuffle partitions: aim for about 100–200 MB per partition. Small files: compact or `OPTIMIZE`.
- OOM: driver (collect, big broadcast) vs executor (skew, huge partitions); fix the data shape before adding memory.

## Lakehouse and Delta (Ch 7)
- Parquet: columnar, row groups, min/max stats → pushdown and pruning.
- Delta = Parquet + `_delta_log` JSON commits + checkpoints → ACID, time travel, MERGE, schema enforcement.
- `OPTIMIZE` (compaction), Z-order or **liquid clustering**, `VACUUM` (deletes old files, which breaks time travel past retention), deletion vectors, CDF.
- Medallion: Bronze raw → Silver clean and conformed → Gold business marts.
- Iceberg: hidden partitioning and wide engine support; Hudi: upsert-heavy; UniForm lets Delta be read as Iceberg.

## Kafka and streaming (Ch 13–14)
- Topic → partitions (unit of parallelism and ordering) → offsets. Consumer group: one partition per consumer.
- `acks=all` + `min.insync.replicas=2` + idempotent producer for durability; transactions for exactly-once.
- Keys decide the partition and ordering; hot keys cause skew.
- Structured Streaming: micro-batch, checkpoint (offsets + state), output modes (append/update/complete), watermark = how late data may be before it's dropped.
- `foreachBatch` + `MERGE` for idempotent upserts. CDC: Debezium reads the WAL/binlog → Kafka → MERGE, handle deletes and ordering.

## Orchestration (Ch 16)
- A DAG of tasks; scheduler, executor, metadata DB, workers. Airflow 3: assets (data-aware scheduling), DAG versioning.
- Tasks must be **idempotent**, and parameterised by the logical date. `catchup` and backfills rerun history.
- Retries with backoff, SLAs/alerts, sensors in deferrable mode, small XComs only.

## dbt and warehouses (Ch 17)
- dbt: `ref` builds the DAG; materializations: view, table, incremental (`is_incremental()`, `unique_key`), ephemeral; snapshots = SCD2; tests: unique, not_null, relationships, accepted_values.
- Snowflake: separate storage and compute, virtual warehouses, micro-partitions, clustering keys, Time Travel, zero-copy clone, streams + tasks, Snowpipe.
- BigQuery: serverless, slots, partition + cluster to cut bytes scanned. Redshift: dist/sort keys, Spectrum, RA3 managed storage.

## Cloud mapping (Ch 18)
| Need | AWS | Azure | GCP |
|---|---|---|---|
| Object storage | S3 | ADLS Gen2 | GCS |
| Spark | EMR, Glue | Databricks, Synapse/Fabric Spark | Dataproc |
| Warehouse | Redshift | Synapse / Fabric Warehouse | BigQuery |
| Streaming | Kinesis, MSK | Event Hubs | Pub/Sub |
| Orchestration | MWAA, Step Functions | ADF, Fabric pipelines | Composer, Workflows |
| Catalog / governance | Glue Catalog, Lake Formation | Purview, Unity Catalog | Dataplex |
| Serverless SQL on lake | Athena | Synapse serverless / Fabric SQL endpoint | BigQuery external tables |

## Data quality and governance (Ch 20)
- Dimensions: completeness, validity, accuracy, consistency, uniqueness, timeliness.
- Checks at boundaries; quarantine bad rows; block or alert depending on severity.
- PII: classify, mask/tokenise, row filters and column masks, retention, erasure (GDPR/DPDP).
- Observability: freshness, volume, schema, distribution, lineage; SLOs with error budgets.

## System design (Ch 22, 26)
1. Requirements (functional + NFRs: volume, latency, freshness, retention, consumers).
2. Estimates (events/day × size → GB/day; peak QPS = average × 3–10).
3. High-level diagram: sources → ingest → storage layers → process → serve → consumers.
4. Deep dive: data model, partitioning, idempotency, late data, failure handling.
5. Operate: monitoring, DQ, cost, security, backfill, evolution.

## Behavioral (Ch 24)
- STAR: Situation (1–2 lines) → Task → **Action (most of the time, "I")** → Result (numbers) → what you learned.
- Have 8 stories: challenge, failure, conflict, ownership, deadline, influence, mentoring, a mistake you fixed.
- End with questions about the team, how success is measured, and on-call.

---

**Next:** [12: Master Question Index](12-master-question-index.md)
