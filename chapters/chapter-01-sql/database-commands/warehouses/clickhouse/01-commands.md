# ClickHouse Commands

> **What it is:** an open-source **columnar OLAP database** built for very fast aggregations over billions of rows: real-time dashboards, logs and event analytics, often fed from **Kafka**. Self-hosted or **ClickHouse Cloud**. It is not transactional, and updates, deletes and joins work differently from a normal warehouse.
> Practice data: [sample-data/postgresql.sql](../../../sample-data/postgresql.sql) is the closest. Adjust it: replace each inline `PRIMARY KEY` with `ENGINE = MergeTree ORDER BY <that column>` after the column list; drop tables one per statement; change `TIMESTAMP` to `DateTime`; and declare `employees.dept_id`, `manager_id` and `email` as `Nullable(…)`, otherwise their NULLs are stored as 0 or `''`.

---

## 1. Architecture in 30 seconds
```
INSERT (a batch of rows) → a new immutable "part" on disk (columnar, sorted by ORDER BY)
                         → background MERGES combine small parts into bigger ones
Query → sparse primary index (one entry per 8,192-row "granule") → read only granules that can match
```
- Every insert creates a part. Many tiny inserts = "Too many parts" errors. **Insert in batches** or use async inserts.
- The primary index is **sparse and not unique**: it skips data, it doesn't stop duplicates.
- Dedup, summing and deletes often happen **later, during merges**, so some results are only "eventually" correct.

---

## 2. Connecting & exploring
Ports: **9000** native (`9440` TLS), **8123** HTTP (`8443` TLS).
```bash
clickhouse-client --host ch.example.com --port 9440 --secure --user analyst --password
clickhouse-client -q "INSERT INTO practice.orders FORMAT CSVWithNames" < orders.csv   # bulk load a file
clickhouse-local -q "SELECT count() FROM file('orders.parquet')"                     # query local files, no server
```
```sql
SELECT version(), currentUser(), currentDatabase(), now();
SHOW DATABASES;  USE practice;  SHOW TABLES;
DESCRIBE TABLE orders;
SHOW CREATE TABLE orders;
SELECT * FROM orders LIMIT 5 FORMAT Vertical;          -- output formats: CSVWithNames, JSONEachRow, …
```

---

## 3. MergeTree tables ⭐ (the core ClickHouse topic)
```sql
CREATE TABLE practice.orders
(
    order_id    UInt64,
    customer_id UInt32,
    order_date  Date,
    amount      Decimal(12, 2),
    status      LowCardinality(String),        -- dictionary-encoded: great for few distinct values
    coupon_code Nullable(String)               -- Nullable costs space and speed; use only when needed
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(order_date)              -- coarse (monthly); for data management, not speed
ORDER BY (customer_id, order_date)             -- sort key = on-disk layout = what the index can skip on
TTL order_date + INTERVAL 2 YEAR;              -- old rows deleted automatically
```
| Clause | Meaning |
|---|---|
| `ORDER BY` | Required. Put the columns you **filter on most** first, low-cardinality before high |
| `PRIMARY KEY` | Optional; defaults to `ORDER BY`. If given, must be a **prefix** of it. Not unique |
| `PARTITION BY` | Separate directories; lets you drop old data cheaply. Too many partitions (daily for years, per user) hurts badly |

Common types: `UInt8…UInt64`, `Int8…Int64`, `Float64`, `Decimal(P,S)`, `String`, `Date`, `DateTime`, `DateTime64(3)`, `Array(T)`, `Map(K,V)`.

---

## 4. The MergeTree family
| Engine | At merge time | Use for |
|---|---|---|
| `MergeTree` | Nothing special | Raw events, facts |
| `ReplacingMergeTree(ver)` | Rows with the same `ORDER BY` key collapse to one (highest `ver`) | Latest state per key, CDC, dedup |
| `SummingMergeTree` | Numeric columns summed per key | Simple counters |
| `AggregatingMergeTree` | Aggregate *states* combined per key | Pre-aggregated uniq/avg/quantiles |

```sql
-- ReplacingMergeTree: latest city per customer
CREATE TABLE practice.customers_latest (customer_id UInt32, city String, updated_at DateTime)
ENGINE = ReplacingMergeTree(updated_at) ORDER BY customer_id;

SELECT * FROM practice.customers_latest FINAL WHERE customer_id = 42;   -- dedup at query time (slower)
SELECT customer_id, argMax(city, updated_at) AS city                   -- same result, no FINAL
FROM practice.customers_latest GROUP BY customer_id;
OPTIMIZE TABLE practice.customers_latest FINAL;    -- force a merge now (expensive; not routine)

-- SummingMergeTree: still query with sum(), merges may not have happened yet
CREATE TABLE practice.daily_revenue (order_date Date, customer_id UInt32, revenue Decimal(18, 2), orders UInt64)
ENGINE = SummingMergeTree ORDER BY (order_date, customer_id);

-- AggregatingMergeTree: write states with -State, read with -Merge
CREATE TABLE practice.customer_stats (customer_id UInt32, active_days AggregateFunction(uniq, Date))
ENGINE = AggregatingMergeTree ORDER BY customer_id;
INSERT INTO practice.customer_stats SELECT customer_id, uniqState(order_date) FROM practice.orders GROUP BY customer_id;
SELECT customer_id, uniqMerge(active_days) FROM practice.customer_stats GROUP BY customer_id;
```

---

## 5. Materialized views ⭐
A ClickHouse materialized view is an **insert trigger**: each block inserted into the source is transformed and written to a target table. It does **not** see rows that existed before it was created and is never "refreshed".
```sql
CREATE MATERIALIZED VIEW practice.mv_daily_revenue TO practice.daily_revenue AS
SELECT order_date, customer_id, sum(amount) AS revenue, count() AS orders
FROM practice.orders GROUP BY order_date, customer_id;

-- Backfill history yourself
INSERT INTO practice.daily_revenue
SELECT order_date, customer_id, sum(amount), count() FROM practice.orders GROUP BY order_date, customer_id;
```
- The `GROUP BY` runs **per inserted block**, so the target should be a Summing/AggregatingMergeTree (or re-aggregate when querying).
- Newer versions also have **refreshable** MVs (`REFRESH EVERY 1 HOUR`) that re-run the whole query on a schedule.

---

## 6. ClickHouse SQL specifics
```sql
SELECT today(), toStartOfMonth(toDate('2026-03-15')), toYYYYMM(today()), addDays(today(), 7),
       dateDiff('day', toDate('2026-01-01'), toDate('2026-03-01')) AS days,      -- 59
       formatDateTime(now(), '%Y-%m'), toTimeZone(now(), 'Asia/Kolkata');

SELECT countIf(status = 'DELIVERED'), sumIf(amount, status = 'DELIVERED'),
       uniq(customer_id) AS approx_distinct, uniqExact(customer_id) AS exact_distinct,
       quantile(0.9)(amount) AS p90, groupArray(order_id) AS ids
FROM practice.orders;

-- Top N per group without window functions ⭐
SELECT customer_id, order_id, amount FROM practice.orders ORDER BY amount DESC LIMIT 2 BY customer_id;

-- Window functions work; QUALIFY too (24.4+)
SELECT * FROM practice.orders QUALIFY row_number() OVER (PARTITION BY customer_id ORDER BY amount DESC) = 1;

SELECT arrayJoin([1, 2, 3]) AS n;                                     -- explode an array into rows
```
**Joins:** the **right-hand table is loaded into memory**, so put the smaller table on the right. Unmatched columns in a LEFT JOIN get **default values (0, '')**, not NULL, unless you `SET join_use_nulls = 1`.

---

## 7. Updates & deletes (mutations)
```sql
-- Mutations rewrite every affected part, asynchronously. Heavy: not for frequent row changes
ALTER TABLE practice.orders UPDATE status = 'CANCELLED' WHERE order_id = 1001;
ALTER TABLE practice.orders DELETE WHERE order_date < '2024-01-01';
SELECT table, command, is_done, latest_fail_reason FROM system.mutations WHERE is_done = 0;

-- Lightweight DELETE: rows hidden at once, physically removed at later merges
DELETE FROM practice.orders WHERE order_id = 1001;

-- Cheapest ways to remove data
ALTER TABLE practice.orders DROP PARTITION 202401;
TRUNCATE TABLE practice.orders;
```
Design for **append-only**: model changes as new rows (ReplacingMergeTree or `argMax`). Very recent releases add a lightweight `UPDATE … SET`; check your version before relying on it.

---

## 8. Table functions: S3, files, URLs
```sql
SELECT count() FROM s3('https://my-bucket.s3.ap-south-1.amazonaws.com/orders/*.parquet', 'Parquet');

-- Load (private bucket: key and secret before the format)
INSERT INTO practice.orders (order_id, customer_id, order_date, amount, status)
SELECT order_id, customer_id, order_date, amount, status
FROM s3('https://my-bucket.s3.ap-south-1.amazonaws.com/orders/*.csv', '<key_id>', '<secret>', 'CSVWithNames');

-- Export
INSERT INTO FUNCTION s3('https://my-bucket.s3.ap-south-1.amazonaws.com/export/orders.parquet', 'Parquet')
SELECT * FROM practice.orders;

SELECT * FROM url('https://example.com/orders.csv', 'CSVWithNames');   -- file() reads the server's user_files dir
-- Also: azureBlobStorage(), deltaLake(), iceberg(), postgresql(), mysql()
```

---

## 9. Kafka engine
Pattern: **Kafka engine table → materialized view → MergeTree table**.
```sql
CREATE TABLE practice.orders_queue (order_id UInt64, customer_id UInt32, order_date Date, amount Decimal(12, 2), status String)
ENGINE = Kafka
SETTINGS kafka_broker_list = 'broker1:9092', kafka_topic_list = 'orders',
         kafka_group_name = 'clickhouse_orders', kafka_format = 'JSONEachRow';

CREATE MATERIALIZED VIEW practice.mv_orders_from_kafka TO practice.orders AS
SELECT order_id, customer_id, order_date, amount, status FROM practice.orders_queue;
```
Delivery is **at-least-once**: expect duplicates and use ReplacingMergeTree in the target. Don't read the Kafka table directly (a SELECT consumes messages; newer versions block it by default).

---

## 10. Clusters: replication & distributed tables (self-hosted)
```sql
CREATE TABLE practice.orders_local ON CLUSTER my_cluster
(order_id UInt64, customer_id UInt32, order_date Date, amount Decimal(12, 2), status String)
ENGINE = ReplicatedMergeTree('/clickhouse/tables/{shard}/orders_local', '{replica}')
ORDER BY (customer_id, order_date);

-- No data of its own: fans queries/inserts out to the shards
CREATE TABLE practice.orders_all ON CLUSTER my_cluster AS practice.orders_local
ENGINE = Distributed(my_cluster, practice, orders_local, cityHash64(customer_id));
```
ClickHouse Keeper (or ZooKeeper) coordinates replicas. In ClickHouse Cloud, plain `MergeTree` is enough.

---

## 11. Monitoring with system tables
```sql
SELECT table, sum(rows) AS rows, count() AS parts, formatReadableSize(sum(bytes_on_disk)) AS size
FROM system.parts WHERE active AND database = 'practice' GROUP BY table;

SELECT query_id, user, elapsed, query FROM system.processes;     -- running now
KILL QUERY WHERE query_id = '<query_id>';

SELECT event_time, query_duration_ms, read_rows, formatReadableSize(memory_usage) AS mem, query
FROM system.query_log WHERE type = 'QueryFinish' ORDER BY event_time DESC LIMIT 10;

EXPLAIN indexes = 1 SELECT count() FROM practice.orders WHERE customer_id = 42;   -- granules skipped?
-- Also: system.merges, system.mutations, system.columns, system.replicas
```

---

## 12. Interview questions
| Question | Short answer |
|---|---|
| Why is ClickHouse fast? | Columnar + compression, sorted data with a sparse index, vectorized execution |
| ORDER BY vs PRIMARY KEY vs PARTITION BY? | Sort layout / index (a prefix of it) / data-management unit |
| How do you handle updates and duplicates? | ReplacingMergeTree + `FINAL` or `argMax`; avoid frequent mutations |
| ClickHouse MV vs Snowflake/Databricks MV? | An insert trigger on new data, not a refreshed query result |

---

## 13. Gotchas
| Gotcha | Detail |
|---|---|
| No real transactions | An insert is atomic per block; no multi-statement `BEGIN … COMMIT` for normal use |
| Dedup is eventual | Replacing/Summing results are final only after merges; use `FINAL` or aggregate at query time |
| Too many parts | Batch inserts, or `SET async_insert = 1` |
| NULL becomes 0 or '' | Columns aren't Nullable by default; LEFT JOIN fills defaults unless `join_use_nulls = 1` |
| PRIMARY KEY isn't unique | Duplicate keys are stored happily; mutations rewrite whole parts |
| `/` returns Float64 | `5/2 = 2.5`; `intDiv(5, 2)` gives 2 |
| Case-sensitive names | Tables, columns and ClickHouse functions (`toDate`) are case-sensitive; standard ones (`COUNT`) aren't |
| MV doesn't backfill | Only new inserts flow through; backfill with `INSERT … SELECT` |
