# 08: JDBC: Parallel Reads with partitionColumn, Pushdown, Writes, Type Traps

> Operational data lives in Postgres, MySQL, SQL Server and Oracle. Spark reads them over **JDBC**. The default read is single-threaded, wrong bounds create skew, and driver type mappings can break your Delta writes. All of it is measured here with SQLite standing in for the database (the options are identical; only the URL and driver change).

## What you'll learn
- Default (1 partition) vs parallel reads (`partitionColumn`, `lowerBound`, `upperBound`, `numPartitions`)
- Why bounds don't filter, and `predicates` for custom slices
- Pushing filters and whole queries into the database; `fetchsize`
- JDBC writes: `batchsize`, connections, overwrite vs truncate, upserts
- Type-mapping surprises

**Lab:** [project/labs/lab_08_jdbc.py](project/labs/lab_08_jdbc.py) · output in [results/labs/lab_08_jdbc.txt](project/results/labs/lab_08_jdbc.txt)

---

## 1. The default read is one task
```
partitions=1 rows per partition=[400000] (3.42s)
```
One connection, one query, one task on one core, however big the cluster. For a 200 GB table that's hours, and one executor holding everything.

## 2. Parallel read
```python
lo, hi = conn.execute("SELECT min(order_id), max(order_id) FROM orders").fetchone()
df = (spark.read.format("jdbc").option("url", url).option("dbtable", "orders")
      .option("partitionColumn", "order_id").option("lowerBound", lo).option("upperBound", hi + 1)
      .option("numPartitions", 8).load())
```
```
bounds from the DB: 1..400000 | partitions=8 rows=[50000, 50000, 50000, 50000, 50000, 50000, 50000, 50000] (1.18s)
```
Spark issues 8 queries, `WHERE order_id < 50001`, `WHERE order_id >= 50001 AND order_id < 100001`, …, `WHERE order_id >= 350001`, run in parallel by 8 tasks with 8 connections. Rules:
- `partitionColumn` must be **numeric, date or timestamp**, ideally indexed and evenly distributed (a dense primary key is perfect).
- **`numPartitions` = concurrent connections to the database.** 200 is a great way to take down production. Agree a limit with the DBA, prefer a **read replica**, and read off-peak.
- Get the bounds from the database (as the pipeline's `jdbc_bounds` does) for exactly the rows you'll read.

## 3. Bounds only decide strides, they don't filter
```
bounds 1..50,000 on 400,000 ids -> rows per partition=[6252, 6249, 6249, 6249, 6249, 6249, 6249, 356254]
on restaurant_id 1..500 (uniform) -> [51135, 49983, 49568, 49802, 49596, 49416, 49318, 51182]
```
Rows outside the bounds aren't dropped; they all land in the first or last partition. Stale bounds → one giant task (Ch 11 skew). A skewed column (most orders from one city) gives the same problem.

For non-numeric keys or custom slices use **predicates**, one WHERE clause per partition:
```python
preds = ["created_at >= '2026-03-01 00:00' AND created_at < '2026-03-01 06:00'", ...]
spark.read.jdbc(url, "orders", predicates=preds, properties={...})
```
```
4 time slices -> partitions=4 rows=[100690, 99752, 99537, 100021]
```
Make sure the predicates cover every row exactly once (no gaps, no overlaps at the boundaries).

## 4. Push work into the database
```
query option (aggregated in SQLite, 7 rows come back): [('city', 'string'), ('n', 'decimal(38,18)'), ('revenue', 'decimal(38,18)')]
DataFrame filter -> PushedFilters: [*IsNotNull(status), *EqualTo(status,CANCELLED)]  (runs as WHERE in the DB; only 2 columns selected)
```
- Simple filters and column selection are **pushed down** automatically (the `*` means fully pushed).
- `query` (or `dbtable` = `"(SELECT ... ) AS t"`) runs arbitrary SQL in the database: aggregate or join there when the result is much smaller. The incremental read in the mini project uses a subquery so only changed rows cross the network: `(SELECT * FROM orders WHERE updated_at > '...') AS src`. Note: `query` can't be combined with `partitionColumn`; use the subquery form in `dbtable` for that.
- Spark 3.x+ can also push down aggregates, limits and top-N for some dialects (`pushDownAggregate`, `pushDownLimit`) ⚠️ VERIFY for your database.

## 5. fetchsize
```
fetchsize=    10: 0.29s
fetchsize= 10000: 0.23s
```
Rows per round trip. Locally the gap is small (no network); over a real network it is large. **Oracle's driver defaults to 10**, which makes big reads crawl over a real network; Postgres fetches everything into memory unless autocommit is off and a fetch size is set. Set 1,000–10,000 explicitly.

## 6. Writing over JDBC
```
wrote 500 rows (sum of orders 400000) in 0.52s with mode=overwrite
```
- Partitions = parallel connections and transactions; `batchsize` (default 1,000) rows per INSERT batch.
- `mode("overwrite")` **drops and re-creates** the table (indexes, grants and constraints gone) unless `truncate=true`.
- `append` with retries can duplicate rows: a failed task's partial inserts may already be committed. For upserts, write to a **staging table** then run one `MERGE` / `INSERT ... ON CONFLICT` in the database.
- For big loads into warehouses, don't use row-by-row JDBC; use the bulk path (stage files + COPY, lesson 10) or the native connector.

## 7. Type-mapping traps (one bit us in the mini project)
SQLite's driver reports `TEXT` columns as `VARCHAR(0)`. `df.dtypes` said `string`, but Spark kept `varchar(0)` in the column metadata, and the Delta write failed:
```
[DELTA_EXCEED_CHAR_VARCHAR_LIMIT] Value "Chennai" exceeds char/varchar type length limitation.
```
The fix in `read_orders_jdbc` is an explicit cast to STRING (`alias(c, metadata={})` does not remove it). Similar traps on real databases: Oracle `NUMBER` without precision → `DECIMAL(38,10)`, SQL Server `DATETIMEOFFSET`, MySQL `TINYINT(1)` → boolean, Postgres `numeric` without scale, time zones on timestamps. The `customSchema` read option overrides types, and `sessionInitStatement` can set the DB session's time zone. Always look at `printSchema()` and a sample before writing a new source to the lake.

## 8. Drivers and secrets
- The JDBC driver jar must be on the classpath: `--packages org.postgresql:postgresql:42.7.4` (the labs use `spark.jars.packages` for `org.xerial:sqlite-jdbc`), cluster libraries, or bundled in the image.
- `user` / `password` options come from the secret store, never inline in notebooks.
- Network: the cluster must reach the database (VPC peering, private endpoints, firewall rules); this is often the slowest part of a project to arrange.

## Try it
1. Re-read with `numPartitions=32`. Does it get faster on your laptop? Why would a DBA object on production?
2. Read only DELIVERED orders for one city using a subquery in `dbtable` together with `partitionColumn`.
3. Write the `restaurant_order_counts` table with `mode=overwrite` and `truncate=true` after creating an index on it in SQLite. Is the index still there?

## Key takeaways
- Default JDBC reads are single-threaded; use `partitionColumn` + bounds from the DB + a `numPartitions` the database can take.
- Bounds decide strides, not filters; stale bounds create skew. Use `predicates` for custom slices.
- Push filters/queries down, set `fetchsize`, write via staging + MERGE, and check type mappings before writing to the lake.

Next: [09: Connectors: Snowflake, Kafka, Cassandra, MongoDB](09-connectors-snowflake-kafka-cassandra-mongo.md)
