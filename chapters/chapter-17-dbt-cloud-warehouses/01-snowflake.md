# 01: Snowflake

> Snowflake is the warehouse you are most likely to meet in a job description next to dbt. Learn its three layers, how it charges, and the features that have no equivalent in a plain database: micro-partition pruning, Time Travel, zero-copy cloning, Streams and Tasks, Snowpipe.

## What you'll learn
- Architecture: storage, compute (virtual warehouses), cloud services
- Micro-partitions, pruning and clustering keys
- Time Travel, Fail-safe and zero-copy cloning
- Streams, Tasks, Dynamic Tables and Snowpipe: Snowflake's built-in ELT
- Cost: credits, warehouse sizing, auto-suspend, multi-cluster

**Lab:** [project/labs/lab_01_warehouse_pruning.py](project/labs/lab_01_warehouse_pruning.py) · output [results/labs/lab_01_warehouse_pruning.txt](project/results/labs/lab_01_warehouse_pruning.txt)

⚠️ NOT RUN: there is no Snowflake account in this course setup. The SQL below follows the Snowflake docs; the lab shows the same pruning idea with Parquet row groups, which is how micro-partition metadata works.

---

## 1. Three layers
| Layer | What it is | You pay for |
|---|---|---|
| **Storage** | Tables stored in Snowflake's own compressed columnar format on cloud object storage (S3 / ADLS / GCS) | TB per month |
| **Compute** | **Virtual warehouses**: clusters you start, resize and suspend. Many warehouses read the same data without copying it | **Credits** per second while running (60 s minimum each time it starts) |
| **Cloud services** | Metadata, optimizer, security, transactions, result cache | Usually free up to 10% of daily compute ⚠️ VERIFY |

The separation means the nightly ELT can run on an L warehouse while analysts use an S warehouse on the same tables, and neither slows the other. Compare with Chapter 7: this is the lakehouse idea (storage separate from compute) done as a managed product.

```sql
CREATE WAREHOUSE elt_wh WITH WAREHOUSE_SIZE = 'MEDIUM' AUTO_SUSPEND = 60 AUTO_RESUME = TRUE;
CREATE WAREHOUSE bi_wh  WITH WAREHOUSE_SIZE = 'SMALL'  AUTO_SUSPEND = 60 AUTO_RESUME = TRUE
                        MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 3 SCALING_POLICY = 'STANDARD';   -- multi-cluster: Enterprise edition
```
- **Scale up** (bigger size) for big, slow queries: each size doubles compute and credits per hour (XS = 1, S = 2, M = 4, L = 8 ...).
- **Scale out** (multi-cluster) for many concurrent users: extra clusters start when queries queue.

## 2. Micro-partitions and pruning
Snowflake splits every table into **micro-partitions** of roughly 50–500 MB uncompressed, automatically, in the order rows arrive. For each one it stores min/max and distinct counts per column. A query with `WHERE order_date = '2026-03-15'` reads only the micro-partitions whose range includes that date.

The lab writes 1.2 M FoodRun orders as Parquet (same idea: row groups with min/max) twice: in arrival order with dates mixed up, and sorted by date and city:
```
query                                                      layout      row groups  MB scanned
... WHERE order_date = '2026-03-15'                        unsorted      24 / 24         12.7
... WHERE order_date = '2026-03-15'                        clustered      1 / 24          0.5
```
Same data, same query, 25x less read. That is what a **clustering key** buys:
```sql
ALTER TABLE fct_orders CLUSTER BY (order_date, restaurant_city);
SELECT SYSTEM$CLUSTERING_INFORMATION('fct_orders', '(order_date)');   -- average depth: lower is better
```
- Automatic Clustering then re-sorts in the background and **costs credits**. Use it only on large tables (multi-TB) whose queries filter on the same columns, and when natural arrival order does not already cluster them.
- Small tables: don't bother. Data loaded daily is often already clustered by date for free.
- **Search Optimization Service** is for point lookups (`WHERE order_id = 123`) on huge tables, a different need.

## 3. Time Travel, Fail-safe, zero-copy cloning
Micro-partitions are immutable: an UPDATE writes new ones and keeps the old ones for a while (like Delta's transaction log in Chapter 7).
```sql
SELECT * FROM fct_orders AT (OFFSET => -60*60);                 -- the table one hour ago
SELECT * FROM fct_orders BEFORE (STATEMENT => '<query_id>');     -- just before a bad UPDATE
UNDROP TABLE fct_orders;                                         -- oops
CREATE DATABASE foodrun_ci CLONE foodrun_prod;                   -- zero-copy: metadata only, seconds
CREATE TABLE fct_orders_fix CLONE fct_orders AT (TIMESTAMP => '2026-03-05 08:00'::timestamp_ltz);
```
- Time Travel retention: 1 day by default, up to 90 days on Enterprise (`DATA_RETENTION_TIME_IN_DAYS`). After it, 7 days of **Fail-safe** that only Snowflake support can restore. ⚠️ VERIFY current limits.
- A clone shares storage until either side changes; you pay only for changed micro-partitions. Teams clone prod for every CI run and every developer (lesson 09 does this with a file copy).
- Longer retention = more storage for tables that change a lot. Use `TRANSIENT` tables (no Fail-safe) for staging data you can rebuild.

## 4. Built-in ELT: Snowpipe, Streams, Tasks, Dynamic Tables
```sql
-- Snowpipe: load files as they land in a stage (S3 event notification -> COPY INTO), serverless
CREATE PIPE raw.orders_pipe AUTO_INGEST = TRUE AS
  COPY INTO raw.orders FROM @raw.s3_orders FILE_FORMAT = (TYPE = 'PARQUET') MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE;

-- Stream: change tracking on a table (inserted/updated/deleted rows since the stream was last consumed)
CREATE STREAM raw.orders_changes ON TABLE raw.orders;

-- Task: scheduled SQL, can run only when the stream has data
CREATE TASK marts.merge_orders WAREHOUSE = elt_wh SCHEDULE = '5 MINUTE'
  WHEN SYSTEM$STREAM_HAS_DATA('raw.orders_changes') AS
  MERGE INTO marts.fct_orders t USING raw.orders_changes s ON t.order_id = s.id
  WHEN MATCHED THEN UPDATE SET status = s.status
  WHEN NOT MATCHED THEN INSERT (order_id, status) VALUES (s.id, s.status);
ALTER TASK marts.merge_orders RESUME;

-- Dynamic table: declare the result and a freshness target; Snowflake keeps it up to date incrementally
CREATE DYNAMIC TABLE marts.city_revenue TARGET_LAG = '15 minutes' WAREHOUSE = elt_wh AS
  SELECT restaurant_city, order_date, SUM(amount_rupees) AS revenue FROM marts.fct_orders
  WHERE status = 'delivered' GROUP BY 1, 2;
```
- Snowpipe Streaming (row-level ingestion from Kafka via the Snowflake Kafka connector) gives seconds of latency without files.
- A stream is consumed (its offset moves) when a DML statement that reads it commits: the same "commit offset with the write" idea as Kafka exactly-once in Chapter 13.
- Streams + Tasks vs dbt + Airflow: Snowflake-native is simple for a few pipelines; dbt gives tests, docs, code review and lineage across hundreds of models. Many teams use dbt for modelling and Snowpipe only for loading.

## 5. Cost control checklist
- `AUTO_SUSPEND = 60` on every warehouse. An idle M warehouse left running all month costs thousands of dollars (lab 02 does the arithmetic).
- Separate warehouses per workload (ELT, BI, data science) so you can size and attribute cost.
- **Resource monitors** with credit quotas and suspend actions; query tags for attribution.
- Use the **result cache** (identical query, unchanged data: free for 24 h) and avoid `SELECT *` on wide tables (columnar storage reads only the columns you name).
- Watch `SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY` for spilling to remote storage (warehouse too small) and partitions scanned vs total (pruning not working).

## 6. Interview answer
> "Snowflake separates storage, compute and services. Data lives in immutable micro-partitions with min/max metadata, so filters prune partitions; clustering keys help only on big tables queried by the same columns. Compute is virtual warehouses billed per second, so auto-suspend and per-workload warehouses are the main cost levers. Immutability gives Time Travel and zero-copy clones, which I use for recovery and for cloning prod into CI. For ELT inside Snowflake there are Snowpipe for loading, Streams for change tracking, Tasks for scheduling and Dynamic Tables for declarative incremental results."

---

**Next:** [02: BigQuery](02-bigquery.md)
