# 10: Writing to Cloud Storage and Warehouses

> Writing a DataFrame is one line; writing it so downstream jobs see complete data, with sane file sizes, on object storage that isn't a real file system, takes a bit more thought. This lesson covers paths and credentials, file layout, commit protocols, and the stage-then-COPY pattern for warehouses.

## What you'll learn
- Cloud paths and how Spark authenticates to them
- File counts and sizes: `partitionBy`, `repartition`, `maxRecordsPerFile`
- Why plain Parquet on object storage needs care, and why table formats fix it
- Loading warehouses: stage files, then bulk load

**Lab:** [project/labs/lab_10_writing_to_storage_and_warehouses.py](project/labs/lab_10_writing_to_storage_and_warehouses.py) · output in [results/labs/lab_10_writing_to_storage_and_warehouses.txt](project/results/labs/lab_10_writing_to_storage_and_warehouses.txt)

---

## 1. Paths and credentials
```
AWS S3                 s3a://foodrun-lake/silver/orders/
Azure ADLS Gen2        abfss://lake@foodrunacct.dfs.core.windows.net/silver/orders/
GCP GCS                gs://foodrun-lake/silver/orders/
Databricks UC volume   /Volumes/main/foodrun/raw/orders/
```
- Open-source Spark uses Hadoop connectors: `s3a://` (hadoop-aws), `abfss://` (hadoop-azure), `gs://` (GCS connector). EMR uses `s3://` (EMRFS).
- Authenticate with **identities, not keys**: instance profiles / IAM roles (AWS), managed identities or service principals (Azure), service accounts (GCP). On Databricks with Unity Catalog, **external locations + storage credentials** grant access per path, and users never see keys.
- Access keys in notebooks or `spark.conf.set("fs.s3a.secret.key", "...")` is a security finding in any review.

## 2. File layout
```
default: 12 files, 4.1 MB | folders: ['order_date=2026-03-01', 'order_date=2026-03-02', 'order_date=2026-03-03']
_SUCCESS marker written: True  (downstream jobs on plain Parquet wait for it)
repartition('order_date') first: 3 files (one per date)
+ maxRecordsPerFile=100000: 12 files (caps huge files without changing parallelism)
```
- Each task writes one file per partition value it holds: 4 tasks × 3 dates = 12 files. With 200 tasks and 365 dates that's 73,000 small files (Ch 9 exercise 19, Ch 11 lesson 11).
- `repartition("order_date")` before `partitionBy("order_date")` → one file per date; add `maxRecordsPerFile` so a big date doesn't become one 20 GB file.
- Target 128 MB–1 GB files. On Delta, `OPTIMIZE` (and Databricks optimized writes / auto compaction) fix sizes after the fact (Ch 7).
- Partition only by low-cardinality columns that queries filter on (date, region); never by ids.

## 3. Committing on object storage
Spark writes task output to temporary locations and "commits" at the end. On HDFS, commit = cheap directory rename. On S3, rename = copy + delete per file: slow, and historically not atomic, so readers could see partial output and failed jobs could leave junk.
- Plain Parquet: readers rely on the `_SUCCESS` marker; use cloud-aware committers (S3A "magic"/directory committers, EMRFS S3-optimized committer) ⚠️ VERIFY your platform's default.
- **Table formats (Delta, Iceberg, Hudi) solve this properly**: data files are written first, then a single atomic log entry makes them visible.
```
log files: ['00000000000000000000.json', '00000000000000000001.json']
```
Readers see version 0 or 1, never half of an append. That's why the lakehouse standard is "write tables, not folders". For multiple clusters writing the same Delta table on S3 you need a commit coordinator (DynamoDB LogStore in open-source Delta; managed on Databricks).

## 4. Loading a warehouse: stage, then bulk load
```
COPY loaded 12 rows into the warehouse table, revenue 599500000.0
```
The lab writes Parquet to a "stage" folder and DuckDB bulk-loads it with `COPY ... FROM '*.parquet'`. Every cloud warehouse works the same way at scale:
| Warehouse | Bulk load |
|---|---|
| Snowflake | `COPY INTO table FROM @stage` (external stage on S3/ADLS/GCS), or Snowpipe for continuous loads |
| Redshift | `COPY table FROM 's3://...' IAM_ROLE ... FORMAT PARQUET` |
| BigQuery | Load job from `gs://...` (or external/BigLake tables that read the lake in place) |
| Synapse / Fabric Warehouse | `COPY INTO` from ADLS |

Why not JDBC inserts? Millions of row-level inserts are slow and expensive; bulk loads are parallel, columnar and transactional. Connectors (lesson 09) do stage + COPY for you. Increasingly the warehouse simply **reads the lake tables directly** (Snowflake/BigQuery on Iceberg, Databricks SQL on Delta), so there's no copy at all (Ch 17, 25).

## 5. A safe write checklist
1. Write to a table format (Delta/Iceberg) or, for plain files, a temp path + atomic swap/`_SUCCESS`.
2. Idempotent: `overwrite` of a partition (`replaceWhere`, dynamic partition overwrite) or MERGE, never blind `append` on re-runs.
3. File sizes 128 MB–1 GB; partition by date-like columns only.
4. Identity-based credentials; no keys in code.
5. Record row counts written (metrics, Ch 20).

## Try it
1. Write the lab's orders with 8 shuffle partitions and `partitionBy("city", "order_date")`. Predict the file count, then check.
2. Re-run the Delta append twice. How many log files and how many rows? How would you make the append idempotent? (Hint: `txnAppId`/`txnVersion` writer options, or MERGE.)
3. In DuckDB, run the COPY twice. What happens to the row count, and how do warehouses avoid double loads? (Snowflake COPY tracks loaded files for 64 days ⚠️ VERIFY.)

## Key takeaways
- Use identity-based access to `s3a://`/`abfss://`/`gs://`; never keys in code.
- Control file counts with `repartition` + `partitionBy` + `maxRecordsPerFile`.
- Table formats make writes atomic on object storage; warehouses are loaded by stage + bulk COPY.

Next: [11: Mini project](11-mini-project-api-and-jdbc-to-lakehouse.md)
