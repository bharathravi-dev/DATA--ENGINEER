# 16: Interview Questions

> Answer with a decision, a reason and a trade-off. Bracketed numbers come from this chapter's labs and mini project.

## Cloud platforms, sizing, cost
1. **Databricks vs EMR vs Dataproc: how do you choose?** Same Spark; differ in management, governance, pricing and integrations. Databricks for notebooks + jobs + ML + Unity Catalog governance; EMR/Dataproc for VM-priced batch, especially with spot; follow the company's cloud and skills.
2. **How would you size a cluster for 1 TB/day?** Executors ~5 cores, heap = memory/1.1; tasks ≈ data/128 MB; pick cores for 2–4 waves within the SLA; start there, then tune from the Spark UI (spill → memory per core, CPU-bound → more cores, one long task → fix skew).
3. **How do you reduce Spark costs?** Tune first (a 4× faster job is 4× cheaper) [Ch 11: 4.7×]; job clusters with auto-termination; spot workers with on-demand driver; right-size nodes; autoscaling; Photon only where it pays; avoid idle all-purpose clusters; track cost per run.
4. **Job cluster vs all-purpose vs serverless?** Job: per-run, isolated, cheaper, start-up delay. All-purpose: shared dev, expensive if left on. Serverless: no sizing, fast start, less control.
5. **Spot instances risks?** Nodes reclaimed → lost executors and shuffle files → recompute; keep driver on-demand; avoid for tight-SLA streaming; use fallback to on-demand.

## spark-submit
6. **Client vs cluster deploy mode?** Driver on the submitting machine vs inside the cluster. Cluster mode for production (survives the submitter, close to executors).
7. **What do `--py-files`, `--files`, `--jars`, `--packages` do?** Ship Python deps, plain files, JVM jars from paths, JVM jars from Maven coordinates.
8. **How does a scheduler know a Spark job failed?** The driver's exit code. Never swallow exceptions. [lab 03: bad date → exit code 2]
9. **Config precedence?** Code > `--conf` > `spark-defaults.conf`. Don't hard-code tuning knobs.

## Orchestration
10. **Databricks Workflows vs Airflow?** Workflows: native, cheap to run, task repair, cluster reuse, but Databricks-only. Airflow: cross-system, Python DAGs, huge provider ecosystem, but you operate it (or pay for MWAA/Composer/Astronomer).
11. **ADF + Databricks: who does what?** ADF: connectivity (incl. on-prem via self-hosted IR), copy into the lake, scheduling, triggering. Databricks: transformations, MERGE, gold.
12. **How do Step Functions run Spark?** `.sync` integrations with Glue `startJobRun` or EMR `addStep`; Retry/Catch per state; EventBridge schedules.
13. **What makes a task safe to retry?** Idempotency: overwrite partitions or MERGE, deterministic inputs (parameterised run date), no side effects that double.

## REST APIs
14. **How do you ingest from a paginated, rate-limited API?** Token from a secret store; follow the pagination signal; max page size; retry 429/5xx with exponential backoff + jitter + `Retry-After`; timeouts; incremental `updated_since`; raw response to bronze. [13 pages, 14 requests at 10 req/s]
15. **Which errors do you retry?** 429, 5xx, timeouts; not 4xx client errors (401 means fix the token, not retry).
16. **Driver vs executors for API calls?** Driver for normal volumes; executors via `mapPartitions` for many independent idempotent calls, with partitions capped to the rate limit. [25 pages: 2.74 s on 1 partition vs 0.94 s on 4]
17. **Incremental API loads: what can go wrong?** Late-arriving rows with old timestamps are skipped by watermark-only loads; deletes are invisible; boundary-second duplicates; saving the watermark before the data. Fix: overlap window + newest-wins MERGE, save state after commit, reconcile periodically. [watermark-only missed the late update; overlap caught it]
18. **How do you make an ingestion idempotent?** Dedupe each batch by key (newest), MERGE with "only if newer", deterministic state handling. [re-run: inserted 0, updated 0]

## JDBC and connectors
19. **How do you read a 200 GB table over JDBC efficiently?** `partitionColumn` on an indexed, evenly distributed numeric column, bounds from the DB, `numPartitions` agreed with the DBA, read replica, `fetchsize`, push filters/columns down, incremental by `updated_at`. [1 partition 3.42 s vs 8 partitions 1.18 s]
20. **What happens if lowerBound/upperBound are wrong?** No filtering; out-of-range rows pile into the first/last partition → skew. [356,254 of 400,000 rows in one partition]
21. **How do you upsert into a relational DB from Spark?** Write to a staging table, then one MERGE / `INSERT ... ON CONFLICT` in the DB; don't rely on retried appends.
22. **A JDBC source wrote fine to Parquet but fails writing to Delta. Ideas?** Type mapping: char/varchar lengths in metadata, DECIMAL precision, timestamps/time zones. Cast explicitly. [SQLite `VARCHAR(0)` → `DELTA_EXCEED_CHAR_VARCHAR_LIMIT`]
23. **How does Spark read Kafka in batch?** `format("kafka")` with `startingOffsets`/`endingOffsets`; tasks map to topic partitions; value is binary → `from_json` with a schema.
24. **Spark + Snowflake: what's pushed down and how are writes done?** Filters, projections, aggregates, joins become Snowflake SQL; writes go via a stage + COPY.
25. **Spark + Cassandra pushdown?** Only partition-key (and ordered clustering-key) predicates; anything else is a full scan.

## Writing
26. **How do you avoid the small files problem on write?** `repartition` by the partition columns before `partitionBy`, `maxRecordsPerFile`, coalesce only for light final stages, Delta `OPTIMIZE`/auto compaction.
27. **Why table formats on object storage?** Atomic commits via a log (no partial reads), ACID MERGE, time travel; plain Parquet relies on `_SUCCESS` and committers.
28. **How do you load Spark output into a warehouse?** Stage Parquet in object storage → bulk COPY/load job, or a connector that does it; or let the warehouse read lake tables directly (Iceberg/Delta).

## Scenario rapid-fire
- *API started returning 429s after you scaled to 64 partitions* → partitions are concurrent callers; cap them, add client-side rate limiting.
- *Nightly JDBC job slowed the production database* → read from a replica, fewer partitions, off-peak, incremental instead of full.
- *Yesterday's refunds aren't in the lake* → watermark on `created_at`/id instead of `updated_at`.
- *Re-run after failure doubled revenue* → append instead of MERGE/partition overwrite; make the write idempotent.
- *Cluster cost doubled with no new data* → all-purpose cluster without auto-termination, autoscaling max raised, or a job that got slower (check the Spark UI history).

---

**Next:** [17: Practice Plan and Checklist](17-practice-plan-and-checklist.md)
