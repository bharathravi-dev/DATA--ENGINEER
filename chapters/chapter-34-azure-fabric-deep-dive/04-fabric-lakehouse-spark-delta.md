# 04: Fabric Lakehouse with Spark and Delta

> A Fabric **lakehouse** is a folder in OneLake (`Tables/` + `Files/`) plus a Spark runtime and an automatic **SQL analytics endpoint**. You write Delta tables with PySpark; T-SQL, Power BI and KQL read them without copies. The lab runs the same notebook code on local Spark 4 + Delta 4.

**Code:** [project/labs/lab_04_lakehouse_spark.py](project/labs/lab_04_lakehouse_spark.py) · **Output:** [results/lab_04_lakehouse_spark.txt](project/results/lab_04_lakehouse_spark.txt) (PySpark 4.0, delta-spark 4.0)

---

## 1. The lab
```
1) bronze_orders: 1051 rows
2) silver_orders: 1051 rows (partitioned by order_date); silver_order_items: 2617 rows
   MERGE refunds run 1: rows updated 6, table version 0 -> 1, refunded rows 6
   MERGE refunds run 2: rows updated 0, table version 1 -> 1, refunded rows 6
3) gold_daily_city: 28 rows, ₹749,773.00; matches Python: True
4) events_small: 80 parquet files after 40 appends; after OPTIMIZE ZORDER BY (city): 1 file(s) in the current version
   history: v40 OPTIMIZE, v39 WRITE, v38 WRITE
   time travel: version 5 had 600 rows; current has 4000
   VACUUM ... RETAIN 168 HOURS DRY RUN: 0 files would be deleted now
5) append with a new column: refused: AnalysisException (schema mismatch); with mergeSchema=true: columns now [..., 'tip']
```
- Gold is ₹749,773, not the ₹753,910 of all delivered orders, because the MERGE turned 6 delivered orders into refunds. The check compares with Python after the same change.
- MERGE with `whenMatchedUpdate(condition="t.status <> r.status")` is **rerun-safe**: run 2 matched the same rows but changed nothing, so Delta wrote no new version.
- 40 small appends made 80 files; `OPTIMIZE` compacted them into 1. Old files stay until VACUUM, which keeps 7 days by default so time travel and running readers still work.

## 2. The MERGE you'll write in every notebook
```python
from delta.tables import DeltaTable
tgt = DeltaTable.forName(spark, "silver_orders")          # in Fabric: a lakehouse table
(tgt.alias("t").merge(refunds.alias("r"), "t.order_id = r.order_id")
    .whenMatchedUpdate(condition="t.status <> r.status", set={"status": "r.status"})
    .whenNotMatchedInsertAll()
    .execute())
```
Deduplicate the source first (one row per key, latest wins), or MERGE fails with "multiple source rows matched".

## 3. Lakehouse vs warehouse vs SQL analytics endpoint
| | Lakehouse (Spark) | SQL analytics endpoint | Warehouse (lesson 06) |
|---|---|---|---|
| Write with | PySpark, Spark SQL, Dataflow Gen2, pipelines | **Read-only** T-SQL (views, functions allowed) | Full T-SQL DML, multi-table transactions |
| Data | Delta in `Tables/`, any files in `Files/` | Same Delta tables | Delta, managed by the warehouse |
| Best for | Engineers, semi-structured data, ML | Analysts querying lakehouse tables | SQL-first teams, star schemas |

The endpoint syncs table metadata in the background; a brand-new table can take a short while to appear. If a query misses fresh data, check sync status before suspecting the pipeline.

## 4. Optimising lakehouse tables (DP-700 "optimize a Lakehouse table")
| Technique | What it does | When |
|---|---|---|
| `OPTIMIZE` (bin-compaction) | Merges small files | After many small appends or streaming |
| **V-Order** | Sorts and encodes Parquet for fast reads by Power BI/SQL | On by default for Power BI-facing tables; costs some write time, so some teams turn it off for write-heavy bronze |
| `ZORDER BY` / **liquid clustering** | Co-locates rows with similar values, so filters skip files | Columns used in filters and joins |
| **Optimized write** | Fewer, bigger files at write time | Partitioned writes |
| Partitioning | Folder per value | Only for big tables and low-cardinality columns (date); over-partitioning makes tiny files |
| `VACUUM` | Deletes unreferenced files after retention | Weekly; never retention below 7 days unless you understand the risk |
| Table maintenance (lakehouse UI or API) | Runs OPTIMIZE + V-Order + VACUUM | Scheduled per table |

## 5. Fabric Spark specifics
- **Runtimes:** **Runtime 2.0** (Spark 4.1, Delta 4.2, Java 21, Python 3.13, Scala 2.13) is GA and the default for new workspaces (October 2026); Runtime 1.3 (Spark 3.5, Delta 3.2) is still available. The lab uses Spark 4 to match. What changes when you upgrade (ANSI mode, VARIANT, materialized lake views) is in [lesson 18](18-fabric-runtime-2-and-materialized-lake-views.md).
- **Starter pools** start in seconds because Fabric keeps warm clusters; custom pools take minutes but let you size nodes. **High-concurrency mode** shares one Spark session across notebooks.
- **Native Execution Engine** (Velox/Gluten) runs Spark SQL in C++ on supported operators; turn it on in the environment for big speedups on scans and aggregations.
- **Environments** hold libraries and Spark settings; attach one to notebooks and job definitions so prod doesn't depend on `%pip install` in a cell.
- `notebookutils` (formerly mssparkutils): `notebookutils.notebook.run()` / `runMultiple()` for DAGs of notebooks, `fs` helpers, `credentials.getSecret()` for Key Vault.
- **Materialized lake views** (GA 2026): declare a view in Spark SQL (`CREATE MATERIALIZED LAKE VIEW ...`) with data-quality constraints, and Fabric keeps it refreshed in dependency order. A lightweight answer to medallion pipelines without hand-written orchestration.

## 6. Schema changes
Delta refuses an append whose schema doesn't match (step 5). Choose explicitly: `mergeSchema=true` to add columns, `overwriteSchema=true` for a deliberate rebuild, or fail and alert. Column mapping (`delta.columnMapping.mode = name`) allows renames and drops.

## Check yourself
1. Why did MERGE run 2 not create a new table version?
2. A streaming job writes 2,000 files a day into a table. What do you schedule, and what do you never set VACUUM retention to?
3. An analyst can SELECT a new lakehouse table in Spark but not yet from the SQL endpoint. What's going on?

---

**Next:** [05: Pipelines, Dataflows and Incremental Loads](05-pipelines-dataflows-incremental-loads.md)
