# 13: Views, Temp Tables, Transactions & ACID

## What you'll learn
- Views, materialized views and temp tables: what they are and when to use each
- Transactions: BEGIN, COMMIT, ROLLBACK, SAVEPOINT
- ACID explained with real examples
- Isolation levels and concurrency problems (dirty read, non-repeatable read, phantom read)
- Locks and deadlocks (basics)
- How Delta Lake, Snowflake and BigQuery provide ACID on big data
- Stored procedures, functions and triggers (awareness)

---

## 1. Views

A **view** is a **saved query** with a name. It stores **no data**; every time you query it, the underlying query runs.

```sql
CREATE OR REPLACE VIEW v_dept_summary AS
SELECT d.dept_name,
       COUNT(e.emp_id)      AS headcount,
       ROUND(AVG(e.salary)) AS avg_salary
FROM departments d
LEFT JOIN employees e ON d.dept_id = e.dept_id
GROUP BY d.dept_name;

SELECT * FROM v_dept_summary ORDER BY headcount DESC;
```
| dept_name | headcount | avg_salary |
|---|---|---|
| Engineering | 4 | 120000 |
| Sales | 3 | 85000 |
| HR | 1 | 65000 |
| Marketing | 0 | NULL |

**Why use views?**
| Reason | Example |
|---|---|
| **Simplify** complex logic | Analysts query `v_dept_summary` instead of rewriting the join |
| **Security** | Expose only some columns or rows (hide salary; show only your region) |
| **Stable interface** | The underlying tables can change; the view's columns stay the same |
| **Consistent definitions** | One definition of "active customer" shared by everyone |

> SQL Server uses `CREATE OR ALTER VIEW`, and MySQL, Oracle, PostgreSQL, Spark and Snowflake use `CREATE OR REPLACE VIEW`. Drop with `DROP VIEW IF EXISTS v_dept_summary;`.

### Materialized view
A **materialized view** **stores the query result physically**, like a cached table, and has to be **refreshed**.
```sql
-- PostgreSQL
CREATE MATERIALIZED VIEW mv_monthly_revenue AS
SELECT DATE_TRUNC('month', order_date)::date AS month, SUM(amount) AS revenue
FROM orders WHERE status <> 'CANCELLED'
GROUP BY 1;

REFRESH MATERIALIZED VIEW mv_monthly_revenue;      -- recompute
```
| | View | Materialized view | Table |
|---|---|---|---|
| Stores data | ❌ | ✅ | ✅ |
| Always up to date | ✅ | ❌ (until refreshed) | — |
| Query speed | Same as the underlying query | **Fast** | Fast |
| Use for | Logic reuse, security | Expensive aggregations queried often | Everything |

| Database | Materialized view support |
|---|---|
| PostgreSQL | `CREATE MATERIALIZED VIEW` + manual `REFRESH` |
| Oracle | Yes; `REFRESH FAST/COMPLETE`, `ON COMMIT`, query rewrite |
| SQL Server | "Indexed views" (`WITH SCHEMABINDING` + a unique clustered index), auto-maintained |
| MySQL | ❌ (emulate with a table + a scheduled refresh) |
| Databricks | Materialized views (refreshed through Lakeflow / DLT pipelines), plus streaming tables |
| Snowflake | Materialized views (auto-maintained; single table, no joins), and **Dynamic Tables** for multi-table logic |
| BigQuery | Materialized views (auto-refreshed incrementally) |
| Redshift | `CREATE MATERIALIZED VIEW … AUTO REFRESH YES` |

---

## 2. Temporary tables

A **temp table** exists only for your **session** (or transaction), is visible only to you, and is dropped automatically when the session ends.
| Database | Syntax |
|---|---|
| PostgreSQL, MySQL, Snowflake | `CREATE TEMPORARY TABLE tmp AS SELECT …;` (`TEMP` works too) |
| SQL Server | `CREATE TABLE #tmp (…)` or `SELECT … INTO #tmp FROM …` (`##tmp` = global temp) |
| Oracle | `CREATE GLOBAL TEMPORARY TABLE tmp (…) ON COMMIT PRESERVE ROWS;` (the structure is permanent; the data is per session). 18c+: private temporary tables `ORA$PTT_…` |
| Spark / Databricks | `CREATE OR REPLACE TEMP VIEW tmp AS SELECT …` (a view, not stored; `CACHE TABLE tmp` to keep it in memory); `df.createOrReplaceTempView("tmp")` |
| BigQuery | `CREATE TEMP TABLE tmp AS …` (inside a script / multi-statement query) |

**When to use:** a large intermediate result reused in several later queries, or to break a huge query into debuggable steps.

---

## 3. Transactions

A **transaction** is a group of SQL statements that must **succeed or fail as one unit**.

**Classic example: a bank transfer** of ₹5,000 from account A to account B:
```sql
BEGIN;                                                    -- start the transaction
UPDATE accounts SET balance = balance - 5000 WHERE id = 'A';
UPDATE accounts SET balance = balance + 5000 WHERE id = 'B';
COMMIT;                                                   -- make both changes permanent
```
If the server crashes after the first UPDATE, the money must not disappear. Without a transaction, A loses ₹5,000 and B never receives it.

```sql
BEGIN;
UPDATE employees SET salary = salary * 2;   -- oops, no WHERE!
SELECT emp_name, salary FROM employees;     -- see the damage (only you can see it)
ROLLBACK;                                   -- undo everything since BEGIN
```

### SAVEPOINT: partial rollback
```sql
BEGIN;
INSERT INTO departments VALUES (5, 'Finance', 'Pune');
SAVEPOINT after_finance;
INSERT INTO departments VALUES (6, 'Legal', 'Delhi');
ROLLBACK TO SAVEPOINT after_finance;        -- undoes only Legal
COMMIT;                                     -- Finance is saved
```

### Transaction syntax across databases
| Database | Start | Autocommit by default? |
|---|---|---|
| PostgreSQL | `BEGIN;` / `START TRANSACTION;` | Yes (each statement commits unless inside BEGIN) |
| MySQL (InnoDB) | `START TRANSACTION;` / `BEGIN;` | Yes (`SET autocommit = 0` to change) |
| SQL Server | `BEGIN TRANSACTION;` / `BEGIN TRAN;` | Yes |
| Oracle | Implicit: a transaction starts with the first DML | **No.** You must `COMMIT`, or the changes are lost when the session ends. DDL auto-commits. |
| Snowflake | `BEGIN;` | Yes |
| BigQuery | `BEGIN TRANSACTION;` (multi-statement) | Yes |
| Databricks / Delta | Each statement is its own atomic transaction (multi-statement transactions are a newer feature) | Yes |

> ⚠️ **DDL inside transactions:** PostgreSQL and SQL Server can roll back `CREATE`/`DROP`/`ALTER`. **Oracle and MySQL commit implicitly before and after DDL**, so the work you did before a `CREATE TABLE` gets committed too.

---

## 4. ACID

| Property | Meaning | Example |
|---|---|---|
| **A**tomicity | All or nothing | Both transfer UPDATEs happen, or neither does |
| **C**onsistency | Every transaction moves the database from one valid state to another (constraints hold) | A CHECK (balance >= 0) prevents a negative balance |
| **I**solation | Concurrent transactions don't see each other's uncommitted work | Two people booking the last seat don't both get it |
| **D**urability | Once committed, the data survives crashes | Written to the write-ahead log or disk before COMMIT returns |

**How databases implement it:** a write-ahead log (WAL / redo log) for durability and atomicity, locks or **MVCC** (multi-version concurrency control) for isolation, and constraints for consistency.

### ACID on big data ⭐ (important for the course and interviews)
Plain data lakes (Parquet files on S3/ADLS) are **not** ACID: a failed Spark job can leave half-written files, and readers can see partial data.

| Technology | How it provides ACID |
|---|---|
| **Delta Lake** | A transaction log (`_delta_log/*.json`) lists which files make up each table version. A write is committed only when its log entry is atomically added; readers always see a complete version. Optimistic concurrency control handles concurrent writers. |
| **Apache Iceberg** | Metadata files + snapshots + an atomic catalog pointer swap |
| **Snowflake** | Immutable micro-partitions + a metadata service, so every DML is ACID; Time Travel keeps old versions |
| **BigQuery** | ACID per DML statement; multi-statement transactions |

```sql
-- Delta: see the transaction history and time travel
DESCRIBE HISTORY practice.customers;
SELECT * FROM practice.customers VERSION AS OF 3;
SELECT * FROM practice.customers TIMESTAMP AS OF '2026-03-01';
RESTORE TABLE practice.customers TO VERSION AS OF 3;
```

---

## 5. Isolation levels & concurrency problems

When transactions run at the same time, these problems can happen:
| Problem | What happens | Example |
|---|---|---|
| **Dirty read** | You read data another transaction hasn't committed (and may roll back) | You see a balance of ₹0 that gets rolled back to ₹5,000 |
| **Non-repeatable read** | You read the same row twice and get different values | Price is 100, someone commits 120, you read 120 |
| **Phantom read** | You run the same query twice and get **new rows** | `COUNT(*)` = 10, someone inserts a row, `COUNT(*)` = 11 |
| **Lost update** | Two transactions read and then write; one overwrites the other | Both read stock = 5, both write stock = 4 (should be 3) |

**Isolation levels** (ANSI), weakest to strongest:
| Level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ UNCOMMITTED | possible | possible | possible |
| READ COMMITTED | ✅ prevented | possible | possible |
| REPEATABLE READ | ✅ | ✅ prevented | possible* |
| SERIALIZABLE | ✅ | ✅ | ✅ prevented |

\* MySQL InnoDB's REPEATABLE READ also prevents most phantoms (via next-key locks), and PostgreSQL's REPEATABLE READ uses snapshots, which prevent phantoms too.

| Database | Default level |
|---|---|
| PostgreSQL, Oracle, SQL Server, Redshift | READ COMMITTED |
| MySQL (InnoDB) | REPEATABLE READ |
| Snowflake | READ COMMITTED |
| Delta Lake | WriteSerializable (writes), Snapshot isolation (reads) |

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;   -- PostgreSQL / SQL Server / MySQL (before the transaction starts)
```

> **SQL Server `NOLOCK`:** `SELECT … FROM t WITH (NOLOCK)` means READ UNCOMMITTED (dirty reads, and it can even skip or duplicate rows). You'll see it in old reporting queries. Avoid it in pipelines, where it can silently produce wrong numbers.

---

## 6. Locks & deadlocks (basics)

- **Shared lock (S):** for reading; many readers allowed at once
- **Exclusive lock (X):** for writing; blocks others
- **Row-level vs table-level locks:** modern OLTP databases lock rows

**Deadlock:** transaction 1 locks row A and wants row B; transaction 2 locks row B and wants row A. Both wait forever, so the database kills one of them (the "deadlock victim") with an error.
```
T1: locks A ───── wants B ⏳
T2: locks B ───── wants A ⏳      → the database aborts T1 or T2
```
**Prevention:** access tables and rows in a consistent order, keep transactions short, and add proper indexes (fewer rows locked).

**`SELECT … FOR UPDATE`** locks the rows you read so nobody changes them before you update them. This prevents lost updates:
```sql
BEGIN;
SELECT stock FROM products WHERE product_id = 1 FOR UPDATE;
UPDATE products SET stock = stock - 1 WHERE product_id = 1;
COMMIT;
```

---

## 7. Stored procedures, functions & triggers (awareness)

| Object | What it is | Data engineering relevance |
|---|---|---|
| **Stored procedure** | Saved SQL + logic (variables, loops, IF), called with `CALL proc()` / `EXEC proc` | Legacy ETL lives in procedures; you'll migrate them to Spark or dbt |
| **User-defined function (UDF)** | Returns a value (scalar) or a table | Reusable logic; in Spark, Python UDFs are slow ([Chapter 7](../../ADDITIONAL_SYLLABUS.md#chapter-7-spark-performance-tuning--testing-)) |
| **Trigger** | Code that runs automatically on INSERT/UPDATE/DELETE | Audit tables, old-style CDC; hidden logic makes debugging hard |

Procedural languages: PL/pgSQL (PostgreSQL), T-SQL (SQL Server), PL/SQL (Oracle), Snowflake Scripting / JavaScript / Python procedures, BigQuery scripting, and Databricks SQL scripting (newer).
```sql
-- PostgreSQL function example
CREATE OR REPLACE FUNCTION annual_salary(monthly NUMERIC) RETURNS NUMERIC AS $$
  SELECT monthly * 12;
$$ LANGUAGE SQL;

SELECT emp_name, annual_salary(salary / 12.0) FROM employees;
```

---

## Common mistakes
1. Forgetting `COMMIT` in Oracle (the changes vanish when you disconnect)
2. Long transactions that hold locks and block everyone
3. Using `NOLOCK` for reporting accuracy
4. Expecting a regular view to be fast (it reruns the query each time)
5. Assuming plain Parquet/CSV data lakes are transactional

## Interview questions
1. What is a view? View vs materialized view?
2. What is a transaction? Explain ACID with an example.
3. What are the isolation levels? What is a dirty read / phantom read?
4. What is a deadlock, and how do you prevent it?
5. How does Delta Lake achieve ACID on object storage?
6. What happens to uncommitted changes if a session disconnects?
7. Temp table vs CTE vs view?
8. What does `SELECT … FOR UPDATE` do?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#13-views-transactions-acid))
1. Create a view `v_customer_revenue` showing each customer's name, order count and non-cancelled revenue (0 for no orders).
2. In a transaction, delete all cancelled orders, check the count, then roll back and confirm that the order still exists.
3. Use a savepoint to insert two products and keep only the first.
4. (Think) Two pipelines MERGE into the same Delta table at the same time. What could happen, and how does Delta handle it?

**Next:** [14-indexes-and-performance.md](14-indexes-and-performance.md)
