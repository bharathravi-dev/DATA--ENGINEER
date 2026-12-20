# 15: Solutions

> Numbers come from [project/results/](project/results/) (2026-12-15, PySpark 4.0.5, local). Items marked ⚠️ NOT RUN are reasoning only.

## A. Cloud platforms and sizing
**1.** AWS: EMR (also Glue, Databricks), `s3://` / `s3a://`. Azure: Databricks, Synapse Spark, HDInsight, Fabric; `abfss://`. GCP: Dataproc (also Databricks), `gs://`.

**2.** Job clusters exist only for the run (no idle cost), are isolated from other users' work (no noisy neighbours, no shared library conflicts), use the job's own config and runtime version (reproducible), and are billed at a lower rate on Databricks than all-purpose compute ⚠️ VERIFY current pricing.

**3.** Leave 1 core + ~1 GB → 31 cores, 255 GB. 31 // 5 = **6 executors × 5 cores** (1 core spare). 255 / 6 = 42.5 GB each including overhead → heap ≈ 42.5 / 1.1 ≈ **38g** (`--executor-memory 38g`, overhead ~4 GB). Memory per core is ~4.5 GB unified: memory-optimised territory.

**4.** 300 GB / 128 MB = 2,400 tasks × 40 s = 96,000 core-seconds. 96,000 / 1,800 s = **~54 cores** (≈ 4 nodes of 15 usable cores), plus headroom (stragglers, scheduling, other stages): ~64–75 cores.

**5.** A = 20 × 0.5 = 10 node-hours; B = 6 × 1.5 = 9 node-hours: **B is slightly cheaper**. Consider: SLA (A finishes an hour earlier), start-up time per node, spot interruptions (longer runs are more exposed), whether A's stages actually scale (if not, A wastes money), and platform fees per node-hour.

## B. spark-submit and orchestration
**6.** Spark: `--master yarn --deploy-mode cluster` and the script path; app: `--date 2026-03-01` (everything after the script). In cluster mode the driver runs inside the cluster (in a YARN container), not on the submitting machine.

**7.** Code wins (`SparkSession.builder.config` > `--conf` > `spark-defaults.conf`). The problem: operators can't tune the job without a code change and redeploy; the flag silently does nothing. Keep tuning knobs out of code (or read them from config/args).

**8.** The run shows **success** (exit code 0) while data is missing or partial; downstream tasks run on bad data and nobody is alerted. Fix: let exceptions propagate (or `sys.exit(1)` after logging), and fail on data-quality violations too. Lab 03 shows a failing job returning exit code 2.

**9.**
```json
{"task_key": "notify_finance", "depends_on": [{"task_key": "quality_checks"}], "job_cluster_key": "etl",
 "spark_python_task": {"python_file": "pipelines/notify_finance.py"}}
```
Lab 04 then prints the run order ending in `quality_checks -> notify_finance`. If you point `depends_on` at a missing key, the lab reports it under "missing dependencies".

**10.** ⚠️ NOT RUN (design). Self-hosted integration runtime on-prem → **ADF Copy activity** pulls changed rows (watermark query) from SQL Server into ADLS Gen2 bronze (Parquet) → ADF triggers a **Databricks job** (job cluster) that MERGEs into silver Delta and builds gold → Unity Catalog governs tables → Power BI/Databricks SQL read gold. Secrets in Key Vault, managed identities for storage, alerts via ADF failure paths or Azure Monitor. Alternative: Databricks Lakeflow Connect / JDBC over private networking ⚠️ VERIFY what's available in your tenant.

## C. REST APIs
**11.** Retry: 429 (respect `Retry-After`), 500, 502, 503, 504, timeouts, connection resets. Don't retry: 400, 401, 403, 404, 422 (the request itself is wrong). Jitter stops many clients that failed together from retrying together and hitting the limit again in sync.

**12.**
```python
class BoundedClient(Client):
    def __init__(self, *a, max_total_seconds=30, **kw):
        super().__init__(*a, **kw)
        self.max_total_seconds = max_total_seconds
        orig_sleep = self.sleep
        def guarded(s):
            if self.stats["waited_s"] > self.max_total_seconds:
                raise APIError(f"gave up after waiting {self.stats['waited_s']:.1f}s")
            orig_sleep(s)
        self.sleep = guarded
```
(`stats["waited_s"]` is updated before `sleep` is called, so the check sees the new total.) ⚠️ NOT RUN as written; adapt and test it with `PartnerAPI(rate=1)`.

**13.** Each page's cursor comes from the previous response, so page N+1 can't be requested before page N returns. Parallelise by **time slicing** (`updated_since=X&until=Y` windows fetched concurrently), by **id ranges / per-id endpoints**, or by using **page-number/offset** endpoints when the data is stable during the read.

**14.** ⚠️ NOT RUN with 900 s. Expected: A (full refresh) catches it; B misses it; C with a 10-minute overlap also misses it (15 > 10). Choose the overlap from measured lateness (p99.9 of `ingested_at − updated_at`) plus margin, and back it with a periodic full reconciliation for anything later.

**15.** If the load fails after the watermark is saved, the next run starts after data that was never loaded: **that window is lost permanently** and silently. Saving after the writes means a failure re-reads the window, which the idempotent MERGE absorbs.

**16.** It fixes **state drift**: the watermark can never disagree with the data (e.g. someone restores silver from a backup, or a run committed data but crashed before saving state). It does **not** fix late data: `max(updated_at)` in silver is the same value strategy B uses, so rows arriving later with older timestamps are still skipped. You still need the overlap.

## D. JDBC and connectors
**17.** `partitionColumn`, `lowerBound`, `upperBound`, `numPartitions` (or `predicates`). `numPartitions` = the maximum number of **concurrent connections/queries** against the database.

**18.** Bounds 1..50,000 on ids up to 400,000: Spark splits 1..50,000 into 8 strides and the last partition gets `order_id >= 43751`, i.e. everything above, 356,254 rows. Bounds don't filter. Get bounds from `SELECT min, max` for the rows you read (as `jdbc_bounds` does), or use `predicates`.

**19.**
```python
where = "status = 'DELIVERED' AND city = 'Pune'"
lo, hi, n = jdbc_bounds(db, where)                      # from pipeline/foodrun_integrations.py
df = (spark.read.format("jdbc").option("url", url).option("driver", "org.sqlite.JDBC")
      .option("dbtable", f"(SELECT * FROM orders WHERE {where}) AS src")
      .option("partitionColumn", "order_id").option("lowerBound", lo).option("upperBound", hi + 1)
      .option("numPartitions", 4).load())
```
(`query` can't be combined with `partitionColumn`, so use the subquery form.) A plain `.filter(...)` on a `dbtable="orders"` read would also be pushed down; the subquery makes it explicit and lets you compute matching bounds.

**20.** Spark's JDBC overwrite **drops and re-creates** the table by default, with Spark-inferred column types and none of the indexes, constraints or grants. Fixes: `.option("truncate", "true")` (TRUNCATE keeps the table definition; not all databases allow it with foreign keys), or write to a staging table and swap/MERGE inside the database.

**21.** (a) Yes (partition key). (b) Yes (partition key + first clustering column). (c) No: clustering column without the partition key → full scan (unless a secondary index/SAI exists). (d) No: regular column → filtered in Spark after a full scan.

## E. Writing
**22.** Worst case 200 × 365 = **73,000 files**. One file per date: `df.repartition("order_date").write.partitionBy("order_date")`, with `maxRecordsPerFile` to split very large dates; on Delta, `OPTIMIZE` later.

**23.** JDBC inserts are row-oriented, go through the warehouse's front end in small batches, aren't parallel at warehouse scale, and are slow and costly. Alternative: write Parquet to a stage on object storage and bulk load it: Snowflake `COPY INTO ... FROM @stage` (or the Snowflake connector, which does this), Redshift `COPY ... FROM 's3://...' IAM_ROLE ... FORMAT PARQUET`. Lab 10 shows the pattern with DuckDB's `COPY`.

## F. Mini project and Project 2
**24.** Orders change after creation (status → REFUNDED, updated_at moves). `created_at` or `order_id` watermarks only see **new** orders, so the 2,000 refunds on day 2 would never reach silver (the run shows `updated 2000`). `updated_at` catches inserts and updates; deletes still need another mechanism.

**25.** ⚠️ NOT RUN as written; sketch:
```python
touched = [r.order_date for r in changed_orders.select("order_date").distinct().collect()]
dates = ", ".join(f"'{d}'" for d in touched)
(gold_for(touched).write.format("delta").mode("overwrite")
    .option("replaceWhere", f"order_date IN ({dates})").save(gold_path))
```
`ingest_orders` would need to return the changed rows (or their dates). Ratings changes affect every date of a restaurant, so either recompute those restaurants' rows too or keep rating out of the date-partitioned gold and join it at query time.

**26.** Template: *Volumes*: 250k orders, 2,550 restaurants over 2 days. *Runs*: day 1 full (200k orders, 2,500 ratings), day 2 incremental (53k orders and 880 ratings read; 50k inserted, 2k updated), re-run changes 0 rows. *Correctness*: gold equals source (198,178 delivered orders, revenue 156,750,682.04). *Tests*: 7 passing. *Tuning*: (add your Ch 11-style before/after table).

---

**Next:** [16: Interview Questions](16-interview-questions.md)
