# 05: Pipelines, Dataflows and Incremental Loads

> Getting data from operational databases into the lake is most of the job. Fabric offers several tools for it (pipelines with Copy activity, **Copy job**, **Mirroring**, Dataflow Gen2, notebooks). The patterns underneath are the same as Ch 14: **watermarks** miss deletes; **change tracking / CDC** doesn't.

**Code:** [project/labs/lab_05_incremental_copy.py](project/labs/lab_05_incremental_copy.py) · **Output:** [results/lab_05_incremental_copy.txt](project/results/lab_05_incremental_copy.txt) (SQL Server 2022 + delta-rs)

---

## 1. The lab
```
1) watermark pattern
   run 1 (first load): copied 163, inserted 163
   rerun with no changes: copied 0
   source changes: 157 new orders, 5 refunds, 2 test orders deleted
   run 2: copied 162 (inserted 157, updated 5)
2) source has 318 rows, target has 320: equal = False  <- the 2 deletes never arrived
3) change tracking: rebuild the target from version 0, then apply changes incrementally
   CHANGETABLE since version 0: 320 changed keys -> target 318 rows, source 318: equal = True
   one more delete + one update: 2 changes (updated 1, deleted 1); equal = True
```

## 2. Pattern 1: high watermark
```sql
SELECT * FROM dbo.orders WHERE modified_at > @last_watermark AND modified_at <= @new_watermark;
-- MERGE into the target on order_id, then save @new_watermark in a control table
```
- Rerun-safe because of MERGE and the stored watermark (the rerun copied 0).
- Misses **hard deletes** (step 2: target 320, source 318) and any update that doesn't touch `modified_at`. Fix with soft deletes in the source, a periodic full key comparison, or real change capture.
- Use `<=` an upper bound captured at the start, not "now" at the end, so rows committed during the copy aren't skipped.

## 3. Pattern 2: SQL Server Change Tracking
```sql
ALTER DATABASE foodrun SET CHANGE_TRACKING = ON (CHANGE_RETENTION = 3 DAYS, AUTO_CLEANUP = ON);
ALTER TABLE dbo.orders ENABLE CHANGE_TRACKING;

SELECT ct.SYS_CHANGE_OPERATION, ct.order_id, o.*            -- I, U or D
FROM CHANGETABLE(CHANGES dbo.orders, @last_version) AS ct
LEFT JOIN dbo.orders o ON o.order_id = ct.order_id;          -- deleted rows come back with NULLs
-- apply upserts and deletes, then store CHANGE_TRACKING_CURRENT_VERSION() read before the query
```
- Returns **net changes per key**, including deletes, with low overhead. It doesn't keep every intermediate value; use **CDC** (`sys.sp_cdc_enable_table`) when you need full history.
- If your stored version is older than `CHANGE_TRACKING_MIN_VALID_VERSION`, changes were cleaned up: do a full reload.

## 4. Fabric options for the same job
| Tool | What it is | Pick when |
|---|---|---|
| **Mirroring** | Near real-time replica of a whole database into OneLake as Delta, managed by Fabric. Sources include Azure SQL, SQL Server, Azure PostgreSQL, Cosmos DB, Snowflake, Oracle and SAP Datasphere (GA 2026), Databricks catalog | You want the tables in OneLake with no pipeline to maintain. Mirroring compute and storage up to a capacity-based limit are free |
| **Copy job** | Simplified copy with built-in **incremental** (watermark or CDC) and upsert to the destination | A few tables, scheduled, no orchestration logic |
| **Pipeline + Copy activity** | ADF-style orchestration: Copy, Lookup, ForEach, If, Notebook, Stored procedure, Web, Teams/Outlook activities | Metadata-driven loads of hundreds of tables, dependencies, error handling |
| **Dataflow Gen2** | Power Query (M), low-code, 300+ connectors | Business-friendly transforms, small to medium volume. Fast copy and staging help at scale |
| **Notebook** | PySpark | Complex logic, big volume, APIs, semi-structured data |

DP-700 asks "choose between Dataflow Gen2, a pipeline and a notebook": **pipeline** orchestrates and copies, **Dataflow Gen2** transforms with low code, **notebook** transforms with code at scale. Most real solutions use a pipeline that calls notebooks.

## 5. A metadata-driven pipeline
```
Lookup  (SELECT table_name, key, watermark_col, last_value FROM etl.control WHERE enabled = 1)
  └─ ForEach table (parallel, batch 8)
        ├─ Copy  source query uses @{item().watermark_col} > '@{item().last_value}'  → Files/bronze/@{item().table_name}/
        ├─ Notebook  merge_to_silver(table=@{item().table_name}, key=@{item().key})
        └─ Stored procedure  etl.set_watermark(@{item().table_name}, @{activity('Copy').output.…})
  On failure → Teams/Outlook activity with @{pipeline().RunId}
```
- Parameters and **dynamic expressions** (`@{pipeline().parameters.run_date}`, `@utcNow()`, `@formatDateTime()`) are explicitly tested in DP-700.
- **Triggers:** schedule, tumbling window (ADF), storage events (file arrived in OneLake/ADLS), and Fabric job events via Activator.
- On-prem sources need the **on-premises data gateway** (Fabric) or a **self-hosted integration runtime** (ADF).

## 6. Azure Data Factory, briefly
ADF is the PaaS ancestor of Fabric pipelines: linked services, datasets, integration runtimes, mapping data flows (Spark-based). Existing ADF estates are common in interviews. Fabric can mount an existing ADF factory, and pipelines can be migrated; mapping data flows don't exist in Fabric (use notebooks or Dataflow Gen2).

## Check yourself
1. Why did the watermark target end with 320 rows when the source had 318?
2. Your stored change tracking version is older than the minimum valid version. What happened and what do you do?
3. 400 SQL Server tables need nightly loads into OneLake. Mirroring, Copy job or a metadata-driven pipeline? Give a reason for each choice you reject.

---

**Next:** [06: Fabric Warehouse and T-SQL](06-fabric-warehouse-tsql.md)
