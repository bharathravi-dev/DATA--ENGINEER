# 14: Indexes & Query Performance

## What you'll learn
- How an index works (B-tree), explained with an analogy
- Clustered vs non-clustered, composite and covering indexes, and the leftmost-prefix rule
- When indexes help and when they hurt
- Reading EXPLAIN plans in PostgreSQL, MySQL, SQL Server, Oracle and Spark
- Sargable queries: writing filters that can use indexes and partition pruning
- Partitioning in OLTP databases and in big-data systems
- What replaces indexes in Spark, Delta, Snowflake and BigQuery
- A checklist of SQL optimization rules

---

## 1. What is an index?

**Analogy:** a textbook's index at the back. To find "MERGE", you don't read all 500 pages; you look up "M" in the sorted index, which points you to page 342.

Without an index, the database does a **full table scan**: it reads every row. With an index, it **seeks** directly to the matching rows.

```sql
CREATE INDEX idx_orders_customer ON orders (customer_id);

-- Now this query can jump straight to customer 1's rows:
SELECT * FROM orders WHERE customer_id = 1;
```

### How a B-tree index looks
```
                        [  root:  3  |  6  ]
                  ┌──────────┼──────────┐
            [1 | 2]      [3 | 4 | 5]     [6 | 7 | 8]      ← sorted keys
             │  │         │  │  │         │  │  │
           rows…        rows…            rows…           ← pointers to table rows
```
- Keys are **sorted**, so the database can binary-search: about log(n) steps. That's 3–4 steps for millions of rows.
- It's great for `=`, `<`, `>`, `BETWEEN`, `ORDER BY`, prefix `LIKE 'abc%'`.
- It's useless for `LIKE '%abc'` (a leading wildcard) or for functions applied to the column.

Other index types: **hash** (equality only), **bitmap** (Oracle: low-cardinality columns in warehouses), **GIN/GiST** (PostgreSQL: JSON, arrays, full-text search), **full-text** (MySQL, SQL Server), **columnstore** (SQL Server analytics).

---

## 2. Kinds of indexes

### Clustered vs non-clustered
| | Clustered index | Non-clustered (secondary) index |
|---|---|---|
| What it is | The **table rows themselves** are stored in index order | A separate structure with keys + pointers to the rows |
| How many | **One** per table | Many |
| Analogy | A phone book (the data itself is sorted by name) | A book's back-of-book index |
| SQL Server | `CREATE CLUSTERED INDEX …` (the PK is clustered by default) | `CREATE NONCLUSTERED INDEX …` |
| MySQL InnoDB | The PRIMARY KEY is always the clustered index | Secondary indexes store the PK as the pointer |
| PostgreSQL | No persistent clustered index (`CLUSTER t USING idx` sorts the table once) | All indexes are secondary |
| Oracle | Index-organized tables (IOT) | Normal B-tree indexes |

### Composite (multi-column) index and the leftmost-prefix rule ⭐
```sql
CREATE INDEX idx_orders_cust_date ON orders (customer_id, order_date);
```
The index is sorted by `customer_id`, then by `order_date` within each customer, like a phone book sorted by (last name, first name).

| Query filter | Uses the index? |
|---|---|
| `WHERE customer_id = 1` | ✅ |
| `WHERE customer_id = 1 AND order_date >= '2026-02-01'` | ✅ (best case) |
| `WHERE order_date >= '2026-02-01'` | ❌ (like finding everyone named "Ravi" in a book sorted by last name) |

**Column order rule:** put equality-filtered columns first and range-filtered columns last.

### Covering index
If the index contains **all** the columns a query needs, the database never touches the table (an "index-only scan"):
```sql
-- PostgreSQL 11+ / SQL Server: INCLUDE adds non-key columns
CREATE INDEX idx_orders_cover ON orders (customer_id) INCLUDE (amount, status);
SELECT amount, status FROM orders WHERE customer_id = 1;   -- answered from the index alone
```

### Unique index
`CREATE UNIQUE INDEX idx_emp_email ON employees (email);` enforces uniqueness (this is how UNIQUE constraints are implemented).

---

## 3. When indexes help and when they hurt

| ✅ Index helps | ❌ Index hurts or is useless |
|---|---|
| Selective filters (returning a small % of rows) | Low-cardinality columns (`status` with 3 values, `gender`), unless bitmap / partial |
| JOIN keys (foreign keys!) | Small tables (a scan is faster) |
| ORDER BY / GROUP BY columns | Write-heavy tables: every INSERT/UPDATE/DELETE must update every index |
| Unique lookups (`WHERE id = ?`) | Queries that return most of the table |
| | Columns wrapped in functions in WHERE |

**Trade-off:** indexes speed up reads, but slow down writes and use storage. **During large bulk loads, a common trick is to drop indexes, load, then rebuild them.**

---

## 4. Reading EXPLAIN plans

`EXPLAIN` shows **how** the database plans to run a query. `EXPLAIN ANALYZE` actually runs it and shows real timings.

### PostgreSQL
```sql
EXPLAIN ANALYZE
SELECT * FROM orders WHERE customer_id = 1;
```
```
Seq Scan on orders  (cost=0.00..1.10 rows=3 width=…) (actual time=0.01..0.02 rows=3 loops=1)
  Filter: (customer_id = 1)
  Rows Removed by Filter: 5
```
On a tiny table, PostgreSQL chooses a **Seq Scan** even when an index exists, because reading 8 rows is cheaper than an index lookup. On millions of rows, you'd see `Index Scan using idx_orders_customer`.

**What to look for:**
| Plan node | Meaning | Red flag when… |
|---|---|---|
| `Seq Scan` / `Table Scan` / `TABLE ACCESS FULL` | Reads the whole table | On a big table with a selective filter |
| `Index Scan` / `Index Seek` | Uses an index | — |
| `Index Only Scan` | Answered from the index alone | — |
| `Nested Loop` | For each outer row, look up the inner | Both inputs large |
| `Hash Join` | Build a hash table on one side | The hash spills to disk |
| `Merge Join` | Both inputs sorted | Expensive sorts added just for it |
| `Sort` | Sorting | Large sorts spilling to disk ("external merge") |
| Estimated vs actual rows | The optimizer's guess vs reality | 10× mismatch → stale statistics: run `ANALYZE` |

### EXPLAIN in other databases
| Database | Command | Look for |
|---|---|---|
| MySQL | `EXPLAIN SELECT …` / `EXPLAIN ANALYZE SELECT …` (8.0.18+) | `type`: `ALL` = full scan (bad), `ref`/`range`/`const` = index; `key` = index used; `rows` |
| SQL Server | SSMS "Include Actual Execution Plan" (Ctrl+M), `SET STATISTICS IO, TIME ON` | Index Seek vs Scan, Key Lookups, warnings (yellow triangles) |
| Oracle | `EXPLAIN PLAN FOR …; SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY);` | `TABLE ACCESS FULL`, `INDEX RANGE SCAN`, cost |
| Spark / Databricks | `EXPLAIN FORMATTED SELECT …`, `df.explain("formatted")`, Spark UI SQL tab | `BroadcastHashJoin` vs `SortMergeJoin`, `Exchange` (= shuffle), `PushedFilters`, `PartitionFilters` |
| Snowflake | `EXPLAIN …` + **Query Profile** | Partitions scanned vs total (pruning), spilling, exploding joins |
| BigQuery | Execution details tab | Bytes processed (= cost!), slot time, stages |

---

## 5. ⭐ Sargable queries

**SARGable = Search ARGument ABLE**: the filter can use an index (or partition pruning or data skipping). The rule: **don't wrap the filtered column in a function or calculation.**

| ❌ Not sargable (full scan) | ✅ Sargable |
|---|---|
| `WHERE YEAR(order_date) = 2026` | `WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'` |
| `WHERE DATE(created_at) = '2026-03-01'` | `WHERE created_at >= '2026-03-01' AND created_at < '2026-03-02'` |
| `WHERE salary * 12 > 1200000` | `WHERE salary > 100000` |
| `WHERE UPPER(email) = 'ASHA@CO.COM'` | Store emails lowercased (or use a functional index) |
| `WHERE email LIKE '%@co.com'` | Store the domain in its own column, or use full-text search |
| `WHERE SUBSTRING(phone,1,3) = '080'` | `WHERE phone LIKE '080%'` |
| `WHERE customer_id = '1'` (string vs int) | `WHERE customer_id = 1` (matching types; no implicit cast) |
| `WHERE COALESCE(status,'X') = 'X'` | `WHERE status = 'X' OR status IS NULL` |

**Functional / expression indexes** exist if you really must filter on a function: PostgreSQL `CREATE INDEX ON employees (LOWER(email));`, Oracle function-based indexes, SQL Server indexed computed columns, MySQL 8 functional indexes.

> **The same rule applies in Spark and Delta.** `WHERE YEAR(event_date) = 2026` on a table partitioned by `event_date` may prevent **partition pruning**, so Spark reads every partition. Use a range on the partition column. (Delta generated columns can help.)

---

## 6. Partitioning

**Partitioning** splits one big table into smaller physical pieces by a column (usually a date). Queries that filter on that column read only the relevant pieces. This is **partition pruning**.

```
orders (partitioned by month)
 ├── 2026-01/   ← WHERE order_date >= '2026-03-01' skips this
 ├── 2026-02/   ← skipped
 └── 2026-03/   ← only this is read
```

| Database | How |
|---|---|
| PostgreSQL | `CREATE TABLE orders (…) PARTITION BY RANGE (order_date);` + `CREATE TABLE orders_2026_03 PARTITION OF orders FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');` |
| MySQL | `PARTITION BY RANGE (YEAR(order_date)) (PARTITION p2025 VALUES LESS THAN (2026), …)` |
| SQL Server | Partition function + partition scheme |
| Oracle | `PARTITION BY RANGE (order_date) INTERVAL (NUMTOYMINTERVAL(1,'MONTH'))` |
| Hive / Spark | `PARTITIONED BY (order_date)` → folders `order_date=2026-03-01/` |
| Databricks (Delta) | `PARTITIONED BY (col)`, or (recommended now) **liquid clustering**: `CLUSTER BY (col)` |
| Snowflake | Automatic **micro-partitions**; optional `CLUSTER BY (col)` for huge tables |
| BigQuery | `PARTITION BY DATE(order_ts)` + `CLUSTER BY customer_id`; `require_partition_filter = TRUE` prevents expensive full scans |

**Partitioning rules for big data:**
- Partition by a column that's **commonly filtered** and has **low-to-medium cardinality** (date, region).
- ❌ Don't partition by high-cardinality columns (user_id): you get millions of tiny files, the **small-file problem**.
- Aim for partitions/files of hundreds of MB to ~1 GB, not KB.
- Chapters 5–7 cover this in depth for Delta and Spark.

---

## 7. What replaces indexes in big-data systems

Warehouses and lakehouses usually **don't use B-tree indexes**. They use:
| Technique | How it works | Where |
|---|---|---|
| **Columnar storage** | Read only the needed columns | Parquet, Delta, Snowflake, BigQuery, Redshift |
| **Partition pruning** | Skip whole partitions/folders | Hive, Spark, Delta, BigQuery |
| **Data skipping (min/max stats)** | Each file stores min/max per column; skip files that can't match | Delta, Iceberg, Parquet, Snowflake micro-partitions |
| **Z-ORDER / liquid clustering / clustering keys** | Co-locate similar values so the min/max stats skip more files | Delta (`OPTIMIZE … ZORDER BY`, `CLUSTER BY`), Snowflake, BigQuery |
| **Bloom filters** | Quick "definitely not in this file" checks | Delta, Parquet, ORC |
| **Sort keys / dist keys** | Physical sort and data placement across nodes | Redshift |
| **Caching** | Keep hot data in memory or SSD | Spark `CACHE`, Databricks disk cache, Snowflake result cache |
| **Broadcast joins** | Avoid shuffling the big table | Spark |

---

## 8. SQL optimization checklist

**Read less data**
- [ ] Select only the needed columns (never `SELECT *` on wide tables)
- [ ] Filter early, on partition/cluster columns, with sargable conditions
- [ ] Filter **before** joining (in a CTE or subquery)

**Join smart**
- [ ] Join on keys of the same data type
- [ ] Check the grain to avoid fan-out; aggregate before joining
- [ ] Index foreign keys (OLTP); broadcast small tables (Spark)
- [ ] Use `EXISTS` / semi-joins instead of `JOIN + DISTINCT`

**Aggregate smart**
- [ ] `UNION ALL` instead of `UNION` when possible
- [ ] `APPROX_COUNT_DISTINCT` where an exact answer isn't needed
- [ ] Avoid `DISTINCT` as a band-aid
- [ ] Use window functions instead of correlated subqueries / self joins

**Avoid**
- [ ] Functions on filtered columns
- [ ] Leading-wildcard `LIKE '%x'`
- [ ] `ORDER BY` in subqueries or CTEs (sort only at the end)
- [ ] Implicit type conversions
- [ ] OFFSET pagination on large tables (use keyset pagination)
- [ ] Row-by-row loops/cursors: think in **sets**

**Maintain**
- [ ] Up-to-date statistics (`ANALYZE`, `UPDATE STATISTICS`, Delta `ANALYZE TABLE … COMPUTE STATISTICS`)
- [ ] Compact small files (`OPTIMIZE` in Delta)
- [ ] Check the plan (`EXPLAIN`) before and after changes

---

## Common mistakes
1. Adding indexes on everything (slow writes)
2. A composite index in the wrong column order
3. Functions on indexed or partition columns in WHERE
4. Partitioning by a high-cardinality column
5. Trusting estimated plans with stale statistics
6. Tuning without measuring (always compare plans and timings before and after)

## Interview questions
1. What is an index? How does a B-tree index work?
2. Clustered vs non-clustered index?
3. What is a composite index? Explain the leftmost-prefix rule.
4. When should you NOT create an index?
5. What is a covering index?
6. What does sargable mean? Give examples.
7. How do you read an execution plan? What's a red flag?
8. Partitioning vs indexing?
9. How do Snowflake / Delta speed up queries without indexes?
10. A query suddenly became slow. How do you troubleshoot it? *(Check the plan; stats changed? data volume grew? an index dropped? parameter sniffing? locks/blocking? skew? a small-file explosion?)*

## Try it yourself (answers in [17-solutions.md](17-solutions.md#14-indexes-and-performance))
1. Rewrite as sargable: `SELECT * FROM orders WHERE EXTRACT(MONTH FROM order_date) = 2 AND EXTRACT(YEAR FROM order_date) = 2026;`
2. Which index would best serve: `SELECT order_id, amount FROM orders WHERE customer_id = ? AND status = 'DELIVERED' ORDER BY order_date DESC;`?
3. Run `EXPLAIN ANALYZE` on a join between orders and customers in PostgreSQL. Which join algorithm was chosen?
4. Why might the optimizer ignore an index on `orders.status`?

**Next:** [15-interview-patterns.md](15-interview-patterns.md)
