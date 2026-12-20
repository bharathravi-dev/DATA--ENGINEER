# 16: Interview Questions

> Azure and Microsoft Fabric data engineering questions, including those behind DP-700. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Platform and storage (Q1–Q7)

**Q1 🟢 What is Microsoft Fabric, and how is it different from Azure Synapse?** *(01, 11)*
A SaaS analytics platform: one capacity bill, one lake (OneLake, Delta), and items for Spark, T-SQL, KQL, pipelines and Power BI that all read the same tables. Synapse was PaaS with separate pools and storage you managed; Fabric is its successor for new work.

**Q2 🟢 What is a capacity, and what is a CU?** *(01)*
A pool of compute bought as an F SKU; an F64 has 64 Capacity Units. All items on it draw CU-seconds from the same pool. Interactive work is smoothed over 5 minutes, background over 24 hours; sustained overuse is throttled.

**Q3 🟢 What is OneLake, and what are shortcuts?** *(02)*
One ADLS Gen2-compatible lake per tenant where Fabric stores everything as Delta. Shortcuts are pointers to data in other places (ADLS, S3, GCS, other workspaces) that look like local folders, with no copy.

**Q4 🟢 Why turn on the hierarchical namespace in a storage account?** *(02)*
Real directories, atomic renames and deletes of folders, and POSIX ACLs. Spark and Delta commit faster and permissions can be set per folder.

**Q5 🟡 Someone is Owner on a storage account but can't read blobs. Why?** *(01, 02)*
Owner is a management-plane role. Reading data needs a data-plane role such as Storage Blob Data Reader (or ACLs). Separation is deliberate.

**Q6 🟡 Rank these from safest: account key, managed identity, user-delegation SAS, service SAS.** *(02)*
Managed identity (no secret) → user-delegation SAS (short-lived, Entra-signed, revocable) → service SAS (key-signed, can't be revoked without rotating the key) → account key (full control). Disable shared-key access in production.

**Q7 🟡 How do you make file landing in ADLS idempotent?** *(02)*
Deterministic paths (`date=YYYY-MM-DD/batch-N`) and overwrite on rerun. Lab 02 reran and still had 7 blobs and 1,051 rows. Random or timestamped names create duplicates.

## B. Streaming (Q8–Q12)

**Q8 🟢 Map Event Hubs concepts to Kafka.** *(03)*
Namespace = cluster, event hub = topic, partition = partition, consumer group = consumer group, checkpoint store = committed offsets. Event Hubs speaks the Kafka protocol, so Kafka clients work with a changed bootstrap server and SASL config.

**Q9 🟡 How is ordering guaranteed in Event Hubs, and what's the cost?** *(03)*
Only within a partition: send with a partition key and all events with that key keep order. Low-cardinality keys skew load: in lab 03, 4 cities on 4 partitions used only 2.

**Q10 🟡 A consumer crashes. What does it reprocess?** *(03)*
Everything after its last checkpoint. Lab 03 checkpointed every event, so B resumed with 0 overlap. Checkpointing every N events means up to N replays, so writes must be idempotent.

**Q11 🟡 Eventstream, Spark Structured Streaming or KQL: how do you choose?** *(03, 07)*
Eventstream to route and lightly transform; KQL (Eventhouse) for second-latency queries, dashboards and time series on append-only events; Spark Structured Streaming for complex stateful logic, joins with lake tables and exactly-once Delta writes.

**Q12 🔴 Design FoodRun's real-time order tracking on Azure.** *(03, 07)*
App and rider events → Event Hubs (partition key = order_id) → Eventstream → Eventhouse table with update policy parsing raw JSON → materialized view `arg_max(ts, *) by order_id` for current state → Real-Time Dashboard and Activator alerts (stuck orders > 45 min). OneLake availability exposes the table as Delta for daily batch analytics. Capture to ADLS for replay.

## C. Lakehouse and Spark (Q13–Q18)

**Q13 🟢 Lakehouse, warehouse or SQL analytics endpoint?** *(04)*
Lakehouse: Spark writes, any file types. SQL analytics endpoint: read-only T-SQL over lakehouse tables. Warehouse: full T-SQL DML and multi-table transactions. Engineers often write in the lakehouse and model gold in a warehouse.

**Q14 🟡 How do you make a Delta MERGE rerun-safe?** *(04)*
Deduplicate the source to one row per key; merge on the business key; update only when values differ (`whenMatchedUpdate(condition="t.status <> r.status")`). In lab 04, run 2 updated 0 rows and created no new version.

**Q15 🟡 What is V-Order and when would you turn it off?** *(04, 08)*
A Parquet write-time sort and encoding that speeds up Power BI and SQL reads. It costs write time, so some teams disable it on write-heavy bronze tables and keep it on gold.

**Q16 🟡 A table has thousands of small files. What do you do?** *(04)*
OPTIMIZE (lab 04: 80 files → 1), optimized write for future writes, fewer partitions, scheduled table maintenance, then VACUUM after retention (default 7 days, not lower without reason).

**Q17 🟡 What happens when a source adds a column?** *(04)*
Delta refuses the append (schema enforcement). Choose `mergeSchema` to evolve deliberately, `overwriteSchema` for a rebuild, or fail and alert.

**Q18 🔴 How do you speed up Fabric Spark jobs?** *(04, Ch 11)*
Native Execution Engine, right pool (starter vs custom), environments instead of `%pip`, high-concurrency sessions, broadcast small dimensions, fix skew, compact inputs, avoid Python UDFs, cache only reused data, and partition by date only on large tables.

## D. Ingestion and orchestration (Q19–Q23)

**Q19 🟢 Pipeline, Dataflow Gen2 or notebook?** *(05)*
Pipeline orchestrates and copies; Dataflow Gen2 transforms with low-code Power Query; notebook transforms with code at scale. Common shape: a pipeline that calls notebooks.

**Q20 🟡 Why does a watermark load miss deletes, and how do you fix it?** *(05)*
Deleted rows never appear in `WHERE modified_at > @wm`. Lab 05 ended with target 320 vs source 318. Fix with change tracking/CDC (lab 05 step 3: equal), soft deletes, or periodic key comparison.

**Q21 🟡 Change Tracking vs CDC in SQL Server?** *(05)*
Change tracking returns net changes per key (I/U/D) with low overhead; you join back for current values. CDC records every change with before/after values from the log. Use CDC when you need history or every intermediate state.

**Q22 🟡 What is Mirroring, and when wouldn't you use it?** *(05)*
Fabric-managed continuous replication of a database into OneLake as Delta. Skip it when the source isn't supported, you need transformations in flight, you only need a few columns of a huge table, or network rules prevent it.

**Q23 🔴 Design a metadata-driven pipeline for 400 tables.** *(05)*
Control table (table, key, watermark/CT version, load type, enabled) → Lookup → ForEach (parallel batches) → Copy to bronze → notebook MERGE → update control row in the same success path → failure path alerts with run ID. Add per-table retries, logging to a run table, and a reconciliation step.

## E. Warehouse and KQL (Q24–Q29)

**Q24 🟢 Name three T-SQL features Fabric Warehouse doesn't support.** *(06)*
Triggers, materialized views, recursive CTEs (also synonyms, `SET TRANSACTION ISOLATION LEVEL`). PRIMARY/UNIQUE/FOREIGN keys only as `NOT ENFORCED`.

**Q25 🟡 If primary keys aren't enforced, how do you prevent duplicates?** *(06)*
The pipeline guarantees uniqueness: dedupe staging, MERGE on the key, and a data-quality test (`COUNT(*) = COUNT(DISTINCT key)`) that blocks publication.

**Q26 🟡 How does row-level security work in T-SQL?** *(06)*
An inline table-valued function returns a row when the user may see it; a security policy applies it as a filter predicate on the table. Lab 06: Meera saw 2 cities, Arjun 4, with one query.

**Q27 🟡 Is dynamic data masking a security boundary?** *(06, 09)*
No. It changes what's displayed; users who can filter on the column can infer values. Use column-level security or exclude the column to truly hide it.

**Q28 🟡 Translate to KQL: latest status per order, and orders per hour.** *(07)*
`OrderStatus | summarize arg_max(ChangedAt, *) by OrderId` and `Orders | summarize count() by bin(Timestamp, 1h)`.

**Q29 🔴 How do you build bronze→silver inside an Eventhouse?** *(07)*
Ingest raw JSON into a `dynamic` column, define a parsing function, attach it as an update policy (transactional) on the typed table. Bad records stay in raw (lab 07: 2 of 31,207). Add a materialized view for latest state and retention/caching policies.

## F. Governance, lifecycle, architecture (Q30–Q35)

**Q30 🟡 Why shouldn't analysts get the Contributor role?** *(09)*
Contributors can read OneLake files directly through Spark, bypassing SQL RLS/CLS. Give item permissions (ReadData, Build) instead, or use OneLake security, which applies to all engines.

**Q31 🟡 How do you promote Fabric items from dev to prod?** *(10)*
Git integration on dev; deployment pipelines with deployment rules, or fabric-cicd from CI with parameter files; database projects for warehouse schemas. Prod changes only through the pipeline, run by a service principal.

**Q32 🟡 A notebook won't start in the morning. Where do you look?** *(10)*
Capacity Metrics app for throttling, Monitoring hub for queued runs, pool limits. Then reschedule background jobs, fix heavy items, use surge protection, or split capacities.

**Q33 🔴 Fabric or Databricks for FoodRun?** *(11)*
Power BI-centric, small team, wants one bill → Fabric. Big ML team, multi-cloud, deep Spark tuning, Unity Catalog → Databricks. Often both: Databricks engineers write Delta on ADLS/OneLake; Fabric serves it with Direct Lake. Decide with workloads, skills and cost from a pilot, not slides.

**Q34 🔴 How does Direct Lake work, and what can make it slow?** *(08)*
The semantic model loads Delta column segments from OneLake into memory on demand and reframes to new versions instead of importing. It slows down with too many small files, no V-Order, high-cardinality columns, SQL views (fallback to DirectQuery on SQL-endpoint models), or tables over the SKU's guardrails.

**Q35 🔴 Walk through migrating Synapse + ADF to Fabric.** *(11, 15 §11)*
Inventory → land data in OneLake (shortcuts) → recreate warehouse objects (migration assistant), rewrite unsupported T-SQL → migrate pipelines, rewrite mapping data flows → parallel run with automated reconciliation → cut over per domain with a read-only rollback window → decommission.

## Rapid fire
| Question | Answer |
|---|---|
| F64 has how many CUs? | 64 |
| Background job smoothing window? | 24 hours |
| Default Delta VACUUM retention? | 7 days (168 hours) |
| Event Hubs Kafka port? | 9093 |
| KQL for `GROUP BY`? | `summarize ... by` |
| Approximate distinct count in KQL? | `dcount()` (HLL); exact: `count_distinct()` |
| Fabric item for alerts on data? | Activator |
| Where are Fabric run histories? | Monitoring hub |
| Lakehouse SQL endpoint: can you INSERT? | No, read-only |
| DP-700 passing score? | 700 |
| Certification DP-700 replaced? | DP-203 (retired 2025) |
| `USER_NAME()` in Fabric returns? | The Entra UPN |

---

**Next:** [17: Practice Plan and Checklist](17-practice-plan-and-checklist.md)
