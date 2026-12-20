# Apache Cassandra Commands (CQL)

> **What it is:** a distributed **wide-column NoSQL** database built for **massive write throughput**, **always-on availability** (no single point of failure) and **linear scaling** (add nodes, get proportionally more capacity). It's used for IoT, messaging, time-series, activity feeds and fraud signals (Netflix, Apple, Uber).
> It's in **Phase 3** of your course (optional), alongside Kafka and Spark Streaming: a common pattern is **Kafka → Spark Structured Streaming → Cassandra**.
> **Managed versions:** DataStax Astra DB, Amazon Keyspaces, Azure Managed Instance for Apache Cassandra. ScyllaDB is a Cassandra-compatible alternative.
> Practice data: [sample-data/cassandra.cql](../../../sample-data/cassandra.cql)

---

## 1. The mindset shift: query-first design

| Relational (PostgreSQL) | Cassandra |
|---|---|
| Design the tables around the **data** (normalize), then write any query | Design the tables around the **queries**, one table per query pattern |
| JOINs combine tables at read time | **No JOINs.** Denormalize: duplicate data into several tables |
| Filter on any column (an index helps) | You can filter efficiently **only on the primary key** |
| ACID transactions | Tunable consistency; lightweight transactions only |
| A single server, or primary + replicas | A peer-to-peer ring; every node is equal |

**Golden rule:** *"What queries will the application run?"* comes first. Then create a table whose primary key answers each query by reading **one partition**.

---

## 2. Architecture (what interviewers ask)
```
            Node A
         ╱          ╲          • Data is spread over the ring by hashing the PARTITION KEY (Murmur3 token)
    Node F            Node B   • Each row is stored on RF (replication factor) nodes, e.g. RF = 3
     │      RING        │      • Any node can coordinate a request (no master)
    Node E            Node C   • Gossip protocol: nodes share their state
         ╲          ╱          • Write path: commit log → memtable (memory) → flushed to SSTables (immutable files on disk)
            Node D             • Compaction merges SSTables; deletes write TOMBSTONES (markers)
```
| Term | Meaning |
|---|---|
| **Keyspace** | Like a database; defines replication |
| **Partition key** | Decides **which node** stores the row; all rows with the same partition key live together |
| **Clustering columns** | Decide the **sort order inside** a partition |
| **Replication factor (RF)** | How many copies of each row exist |
| **Consistency level (CL)** | How many replicas must answer a read/write: `ONE`, `QUORUM` (majority), `LOCAL_QUORUM`, `ALL` |
| **Tombstone** | A delete marker; too many slow reads down |

**Strong consistency rule:** `R + W > RF`. With RF = 3, `QUORUM` writes (2) + `QUORUM` reads (2) = 4 > 3, so reads see the latest write.

**CAP:** Cassandra is **AP** (available and partition-tolerant), with **tunable** consistency per query.

---

## 3. cqlsh basics
```bash
cqlsh localhost 9042                    # connect
cqlsh -f cassandra.cql                  # run a file
cqlsh -e "DESCRIBE KEYSPACES"
```
| Command | Does |
|---|---|
| `DESCRIBE KEYSPACES;` / `DESC KEYSPACES;` | List keyspaces |
| `USE practice;` | Switch keyspace |
| `DESCRIBE TABLES;` | List tables |
| `DESCRIBE TABLE employees_by_dept;` | Show the DDL |
| `CONSISTENCY;` / `CONSISTENCY QUORUM;` | Show/set the consistency level for this cqlsh session |
| `TRACING ON;` | Show how a query executed across nodes |
| `EXPAND ON;` | Vertical output |
| `PAGING OFF;` | Show all rows |
| `COPY t TO 'file.csv' WITH HEADER = true;` | Export (small data) |
| `COPY t FROM 'file.csv' WITH HEADER = true;` | Import (small data) |
| `SOURCE 'file.cql';` | Run a file |
| `EXIT` | Quit |

---

## 4. Keyspaces
```sql
-- Laptop / single node
CREATE KEYSPACE IF NOT EXISTS practice
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Production (multiple data centres)
CREATE KEYSPACE IF NOT EXISTS shop
  WITH replication = {'class': 'NetworkTopologyStrategy', 'dc_mumbai': 3, 'dc_chennai': 3};

ALTER KEYSPACE practice WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 3};
DROP KEYSPACE IF EXISTS practice;
```

---

## 5. Tables & the primary key ⭐
```sql
CREATE TABLE orders_by_customer (
  customer_id  int,
  order_date   date,
  order_id     int,
  amount       int,
  status       text,
  products     list<text>,
  PRIMARY KEY ((customer_id), order_date, order_id)
) WITH CLUSTERING ORDER BY (order_date DESC, order_id ASC);
```
```
PRIMARY KEY ((customer_id), order_date, order_id)
              └─────┬─────┘  └─────────┬────────┘
            PARTITION KEY      CLUSTERING COLUMNS
            → which node       → sort order within the partition
                                 (+ uniqueness: the full primary key identifies a row)
```
Storage view of one partition:
```
partition customer_id = 1  (stored together, sorted by order_date DESC)
 ├── 2026-03-10 | order 7 | 7000  | SHIPPED
 ├── 2026-02-03 | order 3 | 12000 | DELIVERED
 └── 2026-01-05 | order 1 | 60800 | DELIVERED
```

| Primary key form | Partition key | Clustering |
|---|---|---|
| `PRIMARY KEY (id)` | `id` | none (one row per partition) |
| `PRIMARY KEY (a, b, c)` | `a` | `b`, `c` |
| `PRIMARY KEY ((a, b), c)` | **composite** `(a, b)` | `c` |

**Choosing a good partition key:**
- ✅ Spreads data evenly (high cardinality: user_id, device_id)
- ✅ Answers the query in **one partition**
- ❌ Avoid huge partitions (keep them under ~100 MB / ~100k rows). For time series, **bucket by time**: `PRIMARY KEY ((sensor_id, day), reading_ts)`
- ❌ Avoid hot partitions (`status = 'ACTIVE'`, where everyone writes to the same partition)

### Data types
`int`, `bigint`, `varint`, `decimal`, `double`, `text`/`varchar`, `boolean`, `date`, `time`, `timestamp`, `uuid`, **`timeuuid`** (time-ordered unique id), `blob`, `inet`, **collections** `list<T>`, `set<T>`, `map<K,V>`, **`counter`**, user-defined types (`CREATE TYPE`), `frozen<…>`, `vector<float, n>` (Cassandra 5, for AI similarity search).

---

## 6. CRUD: what works and what doesn't

### INSERT is an UPSERT
```sql
INSERT INTO customers (customer_id, customer_name, city) VALUES (1, 'Anil', 'Mysore');
-- If customer 1 exists, this OVERWRITES those columns. No error, no duplicate.
INSERT INTO customers (customer_id, customer_name, city) VALUES (6, 'Gita', 'Pune') IF NOT EXISTS;   -- lightweight transaction (slow; Paxos)

-- TTL: the data expires automatically
INSERT INTO logins_by_user (user_id, login_date) VALUES (9, '2026-03-07') USING TTL 86400;   -- gone after 1 day
SELECT TTL(city), WRITETIME(city) FROM customers WHERE customer_id = 1;
```

### SELECT: you must use the partition key
```sql
-- ✅ Partition key given → a fast, single-partition read
SELECT * FROM orders_by_customer WHERE customer_id = 1;

-- ✅ Partition key + a range on the clustering column (in clustering order)
SELECT * FROM orders_by_customer
WHERE customer_id = 1 AND order_date >= '2026-02-01' AND order_date < '2026-04-01';

-- ✅ LIMIT and the clustering order you defined
SELECT emp_name, salary FROM employees_by_dept WHERE dept_id = 1 LIMIT 2;   -- top 2 salaries (already sorted DESC)

-- ✅ IN on the partition key (use sparingly; it hits several partitions)
SELECT * FROM orders_by_customer WHERE customer_id IN (1, 2);

-- ❌ ERROR: filtering on a non-key column
SELECT * FROM orders_by_customer WHERE status = 'DELIVERED';
-- "Cannot execute this query as it might involve data filtering … use ALLOW FILTERING"

-- ⚠️ ALLOW FILTERING = scan every partition on every node. OK on a laptop; DANGEROUS in production
SELECT * FROM orders_by_customer WHERE status = 'DELIVERED' ALLOW FILTERING;

-- ❌ Not supported: JOIN, subqueries, ORDER BY on a non-clustering column, GROUP BY on non-key columns, LIKE (without a SAI index), OR
```

### Aggregates (only sensible within a partition)
```sql
SELECT COUNT(*), SUM(amount), MAX(amount) FROM orders_by_customer WHERE customer_id = 1;   -- 3, 79800, 60800
SELECT customer_id, COUNT(*) FROM orders_by_customer WHERE customer_id = 1 GROUP BY customer_id;   -- GROUP BY on primary key columns only (3.10+)
-- COUNT(*) over the whole table is a full cluster scan: avoid it (use Spark for analytics)
```

### UPDATE (also an upsert) and DELETE
```sql
UPDATE customers SET city = 'Mysore' WHERE customer_id = 1;
UPDATE customers SET tags = tags + {'vip'} WHERE customer_id = 1;          -- add to a set
UPDATE orders_by_customer SET products = products + ['Bag']
  WHERE customer_id = 1 AND order_date = '2026-03-10' AND order_id = 7;    -- the FULL primary key is needed
UPDATE product_views SET views = views + 1 WHERE product_name = 'Laptop';  -- counter
UPDATE customers SET city = 'Pune' WHERE customer_id = 1 IF city = 'Mysore';   -- conditional (LWT)

DELETE FROM customers WHERE customer_id = 6;                               -- writes a TOMBSTONE
DELETE city FROM customers WHERE customer_id = 1;                          -- delete one column
TRUNCATE customers;
```

### Batches
```sql
-- Use LOGGED batches to keep DENORMALIZED copies in sync (atomic across tables), NOT for bulk loading
BEGIN BATCH
  INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status) VALUES (5, '2026-03-25', 9, 800, 'DELIVERED');
  INSERT INTO orders_by_status (status, order_date, order_id, customer_id) VALUES ('DELIVERED', '2026-03-25', 9, 5);
APPLY BATCH;
```

---

## 7. Querying other columns: the options
| Option | How | When |
|---|---|---|
| **A new table per query** (denormalize) ✅ | `orders_by_status` with `PRIMARY KEY ((status, order_month), order_date, order_id)` | The default answer |
| Materialized view | `CREATE MATERIALIZED VIEW … AS SELECT … PRIMARY KEY (status, …)` | Experimental; often disabled in production |
| Secondary index (legacy) | `CREATE INDEX ON orders_by_customer (status);` | Low-cardinality columns, small clusters |
| **SAI** (Storage-Attached Index, Cassandra 5) | `CREATE INDEX ON orders_by_customer (status) USING 'sai';` | The modern option: supports ranges, multiple predicates, vectors |
| Spark | Read the table into Spark and run any SQL | Analytics and reporting |

---

## 8. Spark + Cassandra (Phase 3 of the course)
```python
# spark-cassandra-connector
df = (spark.read.format("org.apache.spark.sql.cassandra")
      .options(keyspace="practice", table="orders_by_customer")
      .load())
df.filter("customer_id = 1").show()        # pushed down to Cassandra (partition key)

(stream_df.writeStream
   .format("org.apache.spark.sql.cassandra")
   .option("keyspace", "practice").option("table", "orders_by_customer")
   .option("checkpointLocation", "/chk/orders")
   .start())
```

---

## 9. Operations (nodetool)
```bash
nodetool status            # nodes up/down (UN = Up/Normal), load, token ownership
nodetool describecluster
nodetool tablestats practice.orders_by_customer   # partition sizes, read/write latency, tombstones
nodetool repair practice   # anti-entropy repair: sync the replicas (run it regularly)
nodetool flush / compact / cleanup
```

---

## 10. Interview questions
1. What are a partition key and a clustering key?
2. Why doesn't Cassandra support joins? How do you model one-to-many?
3. What does `ALLOW FILTERING` do, and why avoid it?
4. Explain the consistency levels and `R + W > RF`.
5. What's a tombstone? Why can many deletes hurt performance?
6. Why is INSERT an upsert?
7. How would you model sensor readings (1M devices, one reading per second)? *(Partition by `(device_id, day)`, cluster by `reading_ts DESC`, TTL for retention.)*
8. Cassandra vs MongoDB vs HBase?
9. When would you NOT use Cassandra? *(Ad-hoc analytics, joins, strong multi-row transactions, small data.)*

## Gotchas
- Filtering on non-key columns → ALLOW FILTERING → slow full scans
- Huge or unbounded partitions (always bucket time series)
- Deletes and TTLs create tombstones (reads slow down)
- `IN` with many partition keys puts load on the coordinator
- Batches across many partitions aren't a performance tool
- Lightweight transactions (`IF`) are ~4× slower; use them sparingly
- Partition keys can't be NULL (in the sample data, Lakshmi goes into dept 0 "Unassigned")
