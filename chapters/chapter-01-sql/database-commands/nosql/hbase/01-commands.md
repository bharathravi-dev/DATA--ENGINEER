# Apache HBase Commands

> **What it is:** a distributed **wide-column** database that runs on top of **HDFS**, modelled on Google's **Bigtable** paper. It gives fast random reads and writes by **row key** over billions of rows, with strong consistency per row. It's used for time-series, messaging, user event history and serving lookups on Hadoop clusters.
> **As a data engineer** you'll meet it in Hadoop-era platforms (the same ecosystem as [Hive](../../sql/hive/01-commands.md), Phase 1): reading it from Hive or Spark, or migrating it to Delta/Cassandra/Bigtable.
> **Managed:** Amazon EMR (HBase on HDFS or S3), Azure HDInsight (HBase cluster type), Google Cloud Bigtable (HBase-compatible client API).
> **Practice:** standalone mode needs no Hadoop: download a binary release, run `bin/start-hbase.sh`, then `bin/hbase shell` (web UI on port 16010). No HBase script ships with the sample data; section 5 puts a few orders from [sample-data/postgresql.sql](../../../sample-data/postgresql.sql) by hand.

---

## 1. Data model: SQL → HBase
| SQL | HBase |
|---|---|
| Database | **Namespace** (`default`, `hbase`, or your own) |
| Table | Table |
| Primary key | **Row key** (the ONLY indexed field; byte array, sorted) |
| Column | **Column family : qualifier** (`d:status`) |
| Column definition | Only the **column families** are declared; qualifiers are created on the fly per row |
| Cell value | A **versioned** byte array (each version has a timestamp) |
| SQL | Shell / Java API; **Apache Phoenix** adds SQL |

Think of a table as a **sorted, sparse, multi-dimensional map** (illustration):
```
(row key, column family:qualifier, timestamp) → value

row key            d:amount   d:status                       m:channel
0001|20260105|1    60800      DELIVERED                      web
0001|20260310|7    7000       DELIVERED (t2) / SHIPPED (t1)  (no cell: takes no space)
```
- Rows are stored **sorted by row key** (lexicographic byte order). That's what makes range scans fast.
- **Everything is bytes.** HBase has no data types; the client decides how to encode numbers and dates.
- A missing column takes no space (sparse), so rows can have millions of different qualifiers.

---

## 2. Architecture (what interviewers ask)
```
   Client ──(1) where is row X?──► ZooKeeper ──► hbase:meta table (region → RegionServer)
     │
     └──(2) read/write directly──► RegionServer ──► Region [rows 0000 … 4999]
                                        │              ├── MemStore (per column family, in memory)
   HMaster: DDL, region assignment,     │              └── HFiles (on HDFS)
   load balancing (not in the           └── WAL (write-ahead log on HDFS), BlockCache (read cache)
   read/write path)
```
| Component | Role |
|---|---|
| **Region** | A contiguous range of row keys. A table starts with one region and **splits** as it grows |
| **RegionServer** | Serves many regions; handles reads and writes |
| **HMaster** | Creates/drops tables, assigns regions, balances; a standby master takes over on failure |
| **ZooKeeper** | Coordination: master election, server liveness, location of `hbase:meta` |
| **HDFS** | Stores HFiles and the WAL (3× replication gives durability) |

**Write path (LSM tree):** WAL → MemStore → flushed to an immutable **HFile** → **compactions** merge HFiles (minor = a few files, major = all files, and only then are deleted cells really removed).

**CAP:** HBase is **CP**. Each row is served by exactly one RegionServer, so reads are strongly consistent and single-row operations are atomic. When a RegionServer dies, its regions are unavailable for a short time until they're reassigned.

---

## 3. hbase shell basics
| Command | Does |
|---|---|
| `status` / `version` / `whoami` | Cluster health, version, current user |
| `list` | List tables |
| `list_namespace` / `create_namespace 'shop'` | Namespaces (use as `'shop:orders'`) |
| `describe 'orders'` | Column families and their settings |
| `count 'orders'` | Count rows (a full scan: slow on big tables) |
| `exit` | Quit |

---

## 4. Tables & column families
```ruby
# Two column families: d (order data, keep 3 versions) and m (metadata)
create 'orders', {NAME => 'd', VERSIONS => 3}, {NAME => 'm'}

# Pre-split into 8 regions from the start (for salted keys 0–7, see section 6)
create 'events', 'd', SPLITS => ['1', '2', '3', '4', '5', '6', '7']

alter 'orders', {NAME => 'd', TTL => 7776000}          # cells expire after 90 days (seconds)
alter 'orders', {NAME => 'd', COMPRESSION => 'SNAPPY'}
```
Clean-up commands (run these only when you've finished section 5):
```ruby
alter 'orders', 'delete' => 'm'   # drop a column family
truncate 'orders'                 # disable + drop + recreate, empty (truncate_preserve keeps the region splits)
disable 'orders'                  # a table must be disabled before it can be dropped
drop 'orders'
```
- Keep **1–3 column families**. Each family has its own MemStore and files, and they flush together, so many families hurt performance.
- Put columns that are read together in the same family. Family and qualifier names are stored in **every cell**, so keep them short (`d`, not `order_details`).
- `VERSIONS` defaults to **1**.

---

## 5. CRUD: put / get / scan / delete
```ruby
# PUT writes ONE cell. Same row + column again = a new version (an upsert, like Cassandra)
put 'orders', '0001|20260105|1', 'd:amount', '60800'
put 'orders', '0001|20260105|1', 'd:status', 'DELIVERED'
put 'orders', '0001|20260203|3', 'd:amount', '12000'
put 'orders', '0001|20260203|3', 'd:status', 'DELIVERED'
put 'orders', '0001|20260310|7', 'd:amount', '7000'
put 'orders', '0001|20260310|7', 'd:status', 'SHIPPED'
put 'orders', '0003|20260215|4', 'd:amount', '7000'
put 'orders', '0003|20260215|4', 'd:status', 'CANCELLED'

# GET: one row by its exact key (fast)
get 'orders', '0001|20260105|1'
#  COLUMN       CELL
#  d:amount     timestamp=…, value=60800
#  d:status     timestamp=…, value=DELIVERED
get 'orders', '0001|20260105|1', 'd:status'

# Versions: update order 7, then read the history
put 'orders', '0001|20260310|7', 'd:status', 'DELIVERED'
get 'orders', '0001|20260310|7', {COLUMN => 'd:status', VERSIONS => 3}   # DELIVERED (newest), SHIPPED

# SCAN: a range of rows in row-key order
scan 'orders'                                                      # whole table ⚠️
scan 'orders', {ROWPREFIXFILTER => '0001|'}                        # all orders of customer 1 → 1, 3, 7
scan 'orders', {STARTROW => '0001|20260201', STOPROW => '0001|20260301'}   # Feb 2026 → order 3 (STOPROW is exclusive)
scan 'orders', {COLUMNS => ['d:status'], LIMIT => 2}

# Filter on a value: still reads every row in the range (server side), so it's slow on big tables
scan 'orders', {FILTER => "SingleColumnValueFilter('d', 'status', =, 'binary:CANCELLED')"}   # → order 4

# Counters (atomic increments)
incr 'orders', '0001|20260105|1', 'm:views', 1
get_counter 'orders', '0001|20260105|1', 'm:views'

# DELETE (writes a tombstone marker; data is removed at the next major compaction)
delete 'orders', '0003|20260215|4', 'd:amount'      # one column
deleteall 'orders', '0003|20260215|4'               # the whole row
```
Row counting on a real table: `hbase org.apache.hadoop.hbase.mapreduce.RowCounter orders` (a MapReduce job) instead of `count`.

---

## 6. Row key design ⭐
The row key decides **where data lives** (which region) and **which queries are fast** (only get-by-key and prefix/range scans). Design it from your read pattern, like a Cassandra partition key.

**Hotspotting:** a monotonically increasing key (a timestamp, a sequence id) sends **every new write to the last region**, so one RegionServer does all the work while the rest sit idle.
```
20260310101500|evt1   ┐
20260310101501|evt2   ├─ all land in the LAST region → hotspot
20260310101502|evt3   ┘
```
| Technique | Row key example | Trade-off |
|---|---|---|
| **Salting** | `hash(customer_id) % 8` + `\|` + rest → `3\|0001\|20260105\|1` | Spreads writes over 8 regions; a time-range scan across all customers needs 8 scans |
| **Hashing** | `md5(order_id)` prefix | Perfect spread, but no meaningful range scans |
| **Reversing** | Reverse a domain or phone number: `com.example.www` | Spreads keys that share a common prefix |
| **Field promotion** | `customer_id\|order_date\|order_id` | Prefix scan per customer; spread depends on the customer mix |
| **Reverse timestamp** | `customer_id\|(Long.MAX_VALUE − ts)` | Newest rows sort first (scan + LIMIT = "latest N") |

Rules:
- **Zero-pad numbers** (`0001`, not `1`): keys sort as bytes, so `"10" < "9"`.
- Keep keys short (they're repeated in every cell).
- Pre-split the table to match the salt buckets so writes are parallel from day one.

---

## 7. Apache Phoenix: SQL on HBase
Phoenix is a SQL layer with a JDBC driver. It compiles SQL into HBase scans and adds **secondary indexes**.
```sql
-- sqlline.py zk-host:2181
CREATE TABLE orders_p (
  customer_id INTEGER NOT NULL, order_date DATE NOT NULL, order_id INTEGER NOT NULL,
  amount INTEGER, status VARCHAR
  CONSTRAINT pk PRIMARY KEY (customer_id, order_date, order_id)    -- becomes the row key
) SALT_BUCKETS = 8;                                                -- salting done for you

UPSERT INTO orders_p VALUES (1, TO_DATE('2026-01-05', 'yyyy-MM-dd'), 1, 60800, 'DELIVERED');   -- no INSERT, only UPSERT
SELECT customer_id, SUM(amount) FROM orders_p WHERE status <> 'CANCELLED' GROUP BY customer_id;
CREATE INDEX idx_status ON orders_p (status) INCLUDE (amount);     -- a secondary index (another HBase table)
```
Phoenix encodes values in its own binary format: write Phoenix tables through Phoenix, not the shell.

---

## 8. Hive & Spark integration
```sql
-- Hive: an external table mapped onto an existing HBase table
CREATE EXTERNAL TABLE hbase_orders (rowkey STRING, amount INT, status STRING)
STORED BY 'org.apache.hadoop.hive.hbase.HBaseStorageHandler'
WITH SERDEPROPERTIES ("hbase.columns.mapping" = ":key,d:amount,d:status")
TBLPROPERTIES ("hbase.table.name" = "orders");

SELECT status, SUM(amount) FROM hbase_orders GROUP BY status;   -- full scan via Hive
```
```python
# Spark: Apache hbase-connectors (hbase-spark jar, shipped e.g. with Cloudera CDP)
df = (spark.read.format("org.apache.hadoop.hbase.spark")
      .option("hbase.table", "orders")
      .option("hbase.columns.mapping", "rowkey STRING :key, amount STRING d:amount, status STRING d:status")
      .option("hbase.spark.use.hbasecontext", False)
      .load())
df.write.format("delta").mode("overwrite").saveAsTable("bronze.hbase_orders")   # typical migration step
```
For big migrations, take a **snapshot** (`snapshot 'orders', 'orders_snap'`) instead of scanning a live table.

---

## 9. HBase vs Cassandra
| | HBase | Cassandra |
|---|---|---|
| Architecture | Master-based (HMaster + RegionServers); needs HDFS and ZooKeeper | Masterless peer-to-peer ring |
| CAP | **CP**: strong consistency per row | **AP**: tunable consistency |
| Data placement | Rows sorted by key across the cluster → range scans over keys, but hotspot risk | Partition key hashed → even spread; ranges only inside a partition |
| Query interface | Shell / Java API (Phoenix for SQL) | CQL (SQL-like) |
| Node failure | Its regions are briefly unavailable until reassigned | Other replicas keep serving |
| Fits best | Existing Hadoop stack, consistent reads, key-range scans | Always-on, write-heavy, multi-region apps |

---

## Interview questions
1. Explain the HBase data model (row key, column family, qualifier, timestamp).
2. What do HMaster, RegionServer and ZooKeeper do? Is HMaster in the read path?
3. What is region hotspotting, and how do salting and hashing fix it?
4. Why keep the number of column families small?
5. How do versions and TTL work?
6. HBase vs Cassandra? HBase vs Hive? *(HBase = low-latency random reads/writes by key; Hive = batch SQL over files.)*

## Gotchas
- The row key is the **only index**: a filter on any other column scans the whole range
- Monotonic row keys (timestamps, sequences) cause **hotspotting**
- Everything is bytes: numbers put as strings sort lexicographically (`"10" < "9"`); zero-pad them
- Too many column families, or long family/qualifier names, waste memory and disk
- Deletes write tombstones; space is reclaimed only at **major compaction**
- `count` and unbounded `scan` on big tables are slow; use `RowCounter` or Spark
- `drop` requires `disable` first
- No multi-row transactions, joins or native secondary indexes (Phoenix adds indexes)
