# 12: DDL, DML, MERGE & Permissions

## What you'll learn
- DDL: CREATE, ALTER, DROP, TRUNCATE, RENAME, plus CTAS and CREATE TABLE LIKE
- Constraints: PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, CHECK, DEFAULT
- Auto-increment / identity columns in every database
- DML: INSERT (single, multi-row, insert-select), UPDATE (including UPDATE with JOIN), DELETE
- DELETE vs TRUNCATE vs DROP
- ⭐ MERGE / UPSERT in every database: the core of incremental data loading
- DCL: GRANT / REVOKE, users and roles

---

## 1. DDL: defining structure

### 1.1 CREATE TABLE
```sql
CREATE TABLE IF NOT EXISTS employees_demo (
  emp_id      INT           PRIMARY KEY,
  emp_name    VARCHAR(50)   NOT NULL,
  email       VARCHAR(100)  UNIQUE,
  dept_id     INT           REFERENCES departments(dept_id),   -- foreign key
  salary      DECIMAL(10,2) CHECK (salary > 0),
  status      VARCHAR(10)   DEFAULT 'ACTIVE',
  created_at  TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
);
```

### 1.2 Constraints
| Constraint | Meaning | Example |
|---|---|---|
| `PRIMARY KEY` | Unique + not null; one per table | `emp_id INT PRIMARY KEY` |
| `FOREIGN KEY` | Value must exist in the referenced table | `REFERENCES departments(dept_id)` |
| `UNIQUE` | No duplicates (NULLs allowed; see [05](05-null-handling.md#6-null-in-other-places)) | `email UNIQUE` |
| `NOT NULL` | Value required | `emp_name NOT NULL` |
| `CHECK` | A custom rule | `CHECK (salary > 0)` |
| `DEFAULT` | Value used when none is given | `DEFAULT 'ACTIVE'` |

**Foreign-key actions** (what happens to children when the parent row is deleted or updated):
```sql
dept_id INT REFERENCES departments(dept_id) ON DELETE SET NULL    -- or CASCADE, RESTRICT, NO ACTION
```

**Table-level constraint syntax** (needed for composite keys):
```sql
CREATE TABLE order_items_demo (
  order_id   INT,
  product_id INT,
  quantity   INT NOT NULL,
  CONSTRAINT pk_order_items PRIMARY KEY (order_id, product_id),
  CONSTRAINT fk_oi_order FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
```

> ⚠️ **In warehouses and lakehouses, constraints are mostly NOT enforced.** In Snowflake, BigQuery, Redshift and Databricks (Unity Catalog), PK/FK/UNIQUE constraints are **informational**: they help the optimizer and documentation, but duplicates can still be inserted. Only `NOT NULL` (and `CHECK` in Delta) are enforced. **Data quality checks in the pipeline must enforce uniqueness.** This is a common interview question.

### 1.3 Auto-increment / identity columns
| Database | Syntax |
|---|---|
| PostgreSQL 10+ | `id INT GENERATED ALWAYS AS IDENTITY` (older: `id SERIAL`) |
| MySQL | `id INT AUTO_INCREMENT PRIMARY KEY` |
| SQL Server | `id INT IDENTITY(1,1) PRIMARY KEY` |
| Oracle 12c+ | `id NUMBER GENERATED ALWAYS AS IDENTITY` (older: `CREATE SEQUENCE` + trigger) |
| Databricks (Delta) | `id BIGINT GENERATED ALWAYS AS IDENTITY` (values unique and increasing, but **not** consecutive) |
| Snowflake | `id INT AUTOINCREMENT` or `IDENTITY(1,1)` (may have gaps) |
| BigQuery | none; use `GENERATE_UUID()` or `ROW_NUMBER()` |
| Redshift | `id BIGINT IDENTITY(1,1)` |

> In distributed systems (Spark, Snowflake), identity values have **gaps** and aren't in insert order. Never rely on them being consecutive. For **surrogate keys** in warehouses, teams often use a hash of the business key, e.g. `MD5(CONCAT_WS('|', source, customer_id))`. Chapter 4 covers this.

### 1.4 CTAS and copies
```sql
-- CREATE TABLE AS SELECT: structure + data from a query (used constantly in data engineering)
CREATE TABLE high_earners AS
SELECT emp_id, emp_name, salary FROM employees WHERE salary > 100000;

-- Structure only (no rows)
CREATE TABLE emp_empty AS SELECT * FROM employees WHERE 1 = 0;
```
| Database | Copy structure only | Replace if it exists |
|---|---|---|
| PostgreSQL | `CREATE TABLE t2 (LIKE t1 INCLUDING ALL);` | `DROP TABLE IF EXISTS` + `CREATE` |
| MySQL | `CREATE TABLE t2 LIKE t1;` | `DROP TABLE IF EXISTS` + `CREATE` |
| SQL Server | `SELECT * INTO t2 FROM t1 WHERE 1 = 0;` (SELECT INTO = CTAS) | `DROP TABLE IF EXISTS` + `CREATE` |
| Oracle | `CREATE TABLE t2 AS SELECT * FROM t1 WHERE 1 = 0;` | `CREATE OR REPLACE` not supported for tables (23ai has `IF NOT EXISTS`) |
| Spark / Databricks | `CREATE TABLE t2 LIKE t1;` · `CREATE TABLE t2 SHALLOW/DEEP CLONE t1;` | **`CREATE OR REPLACE TABLE t AS SELECT …`** |
| Snowflake | `CREATE TABLE t2 LIKE t1;` · `CREATE TABLE t2 CLONE t1;` (zero-copy) | `CREATE OR REPLACE TABLE` |
| BigQuery | `CREATE TABLE t2 LIKE t1;` · `CREATE TABLE t2 COPY t1;` | `CREATE OR REPLACE TABLE` |

### 1.5 ALTER TABLE
| Task | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Delta | Snowflake |
|---|---|---|---|---|---|---|
| Add column | `ADD COLUMN c INT` | `ADD COLUMN c INT` | `ADD c INT` | `ADD (c NUMBER)` | `ADD COLUMNS (c INT)` | `ADD COLUMN c INT` |
| Drop column | `DROP COLUMN c` | `DROP COLUMN c` | `DROP COLUMN c` | `DROP COLUMN c` | `DROP COLUMN c` (needs column mapping enabled) | `DROP COLUMN c` |
| Rename column | `RENAME COLUMN a TO b` | `RENAME COLUMN a TO b` | `EXEC sp_rename 't.a', 'b', 'COLUMN'` | `RENAME COLUMN a TO b` | `RENAME COLUMN a TO b` (column mapping) | `RENAME COLUMN a TO b` |
| Change type | `ALTER COLUMN c TYPE BIGINT` | `MODIFY c BIGINT` | `ALTER COLUMN c BIGINT` | `MODIFY (c NUMBER(19))` | limited (widening only); otherwise rewrite the table | `ALTER COLUMN c SET DATA TYPE …` (limited) |
| Rename table | `ALTER TABLE a RENAME TO b` | `RENAME TABLE a TO b` | `EXEC sp_rename 'a', 'b'` | `RENAME a TO b` | `ALTER TABLE a RENAME TO b` | `ALTER TABLE a RENAME TO b` |
| Add constraint | `ADD CONSTRAINT pk PRIMARY KEY (id)` | same | same | same | `ADD CONSTRAINT c CHECK (…)` | same (not enforced) |

> **Schema evolution** (sources adding or changing columns) is a big topic in data engineering. Delta Lake handles it with `mergeSchema` / `ALTER TABLE`. It's covered in the course and in Chapter 6.

### 1.6 DROP and TRUNCATE
```sql
TRUNCATE TABLE emp_empty;               -- removes ALL rows, keeps the structure
DROP TABLE IF EXISTS emp_empty;         -- removes the table (structure + data)
```

---

## 2. DML: changing data

### 2.1 INSERT
```sql
-- Single row, listing the columns (always list them; it's safer if columns are added later)
INSERT INTO departments (dept_id, dept_name, location) VALUES (5, 'Finance', 'Pune');

-- Multiple rows (not in Oracle before 23ai; use INSERT ALL or separate statements)
INSERT INTO departments (dept_id, dept_name, location) VALUES
  (6, 'Legal', 'Delhi'),
  (7, 'Support', 'Kochi');

-- Insert from a query (INSERT … SELECT): the workhorse of batch ETL
INSERT INTO high_earners (emp_id, emp_name, salary)
SELECT emp_id, emp_name, salary FROM employees WHERE salary > 100000;
```
Oracle (pre-23ai) multi-row insert:
```sql
INSERT ALL
  INTO departments VALUES (6, 'Legal', 'Delhi')
  INTO departments VALUES (7, 'Support', 'Kochi')
SELECT 1 FROM dual;
```
**Overwrite patterns in big data:**
| Database | Replace all data | Replace one partition |
|---|---|---|
| Spark / Hive | `INSERT OVERWRITE TABLE t SELECT …` | `INSERT OVERWRITE TABLE t PARTITION (dt='2026-03-01') SELECT …` |
| Databricks (Delta) | `INSERT OVERWRITE t SELECT …` | `INSERT INTO t REPLACE WHERE dt = '2026-03-01' SELECT …` |
| Snowflake | `INSERT OVERWRITE INTO t SELECT …` | DELETE + INSERT in a transaction |
| BigQuery | `CREATE OR REPLACE TABLE`, or a `WRITE_TRUNCATE` load job | write to a partition decorator `t$20260301` |

### 2.2 UPDATE
```sql
UPDATE employees
SET salary = salary * 1.10,
    email  = COALESCE(email, LOWER(emp_name) || '@co.com')
WHERE dept_id = 1;
```
> ⚠️ **An UPDATE or DELETE without WHERE changes every row.** Habit: write the `SELECT … WHERE` first, check the rows, then change SELECT to UPDATE. Wrap risky changes in a transaction (`BEGIN … ROLLBACK/COMMIT`).

**UPDATE using another table (UPDATE with JOIN): the syntax differs a lot**
"Set each customer's city to the latest value from customer_updates":
```sql
-- PostgreSQL / Redshift / Snowflake: UPDATE … FROM
UPDATE customers c
SET city = u.city
FROM (SELECT DISTINCT ON (customer_id) customer_id, city
      FROM customer_updates ORDER BY customer_id, updated_at DESC) u
WHERE c.customer_id = u.customer_id;
```
```sql
-- MySQL: UPDATE … JOIN
UPDATE customers c
JOIN customer_updates u ON c.customer_id = u.customer_id
SET c.city = u.city
WHERE u.updated_at = (SELECT MAX(updated_at) FROM customer_updates x WHERE x.customer_id = u.customer_id);
```
```sql
-- SQL Server: UPDATE alias … FROM … JOIN
UPDATE c
SET c.city = u.city
FROM customers c
JOIN (SELECT customer_id, city,
             ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) AS rn
      FROM customer_updates) u
  ON c.customer_id = u.customer_id AND u.rn = 1;
```
```sql
-- Oracle: correlated subquery (or MERGE)
UPDATE customers c
SET city = (SELECT u.city FROM customer_updates u
            WHERE u.customer_id = c.customer_id
            ORDER BY u.updated_at DESC FETCH FIRST 1 ROW ONLY)
WHERE EXISTS (SELECT 1 FROM customer_updates u WHERE u.customer_id = c.customer_id);
```
In **Spark / Databricks and BigQuery**, use `MERGE` (below) for updates from another table.

### 2.3 DELETE
```sql
DELETE FROM orders WHERE status = 'CANCELLED';

-- Delete using another table
DELETE FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);   -- customers with no orders
```

### 2.4 DELETE vs TRUNCATE vs DROP ⭐
| | DELETE | TRUNCATE | DROP |
|---|---|---|---|
| What's removed | Selected rows (WHERE) | **All** rows | Table + data + indexes + permissions |
| Category | DML | DDL | DDL |
| WHERE allowed | ✅ | ❌ | ❌ |
| Speed on a big table | Slow (row by row, logged) | Fast (deallocates data pages) | Fast |
| Can roll back | ✅ | PostgreSQL & SQL Server: ✅ inside a transaction · Oracle & MySQL: ❌ (auto-commits) | PostgreSQL & SQL Server: ✅ in a transaction · Oracle: recycle bin (`FLASHBACK TABLE … TO BEFORE DROP`) |
| Fires triggers | ✅ | ❌ | ❌ |
| Resets identity | ❌ | ✅ (most databases) | — |
| Delta Lake | Logical delete (time travel can restore it) | Supported | Managed table: data deleted (`UNDROP TABLE` in Unity Catalog within the retention window) |
| Snowflake | Time Travel can restore it | Time Travel can restore it | `UNDROP TABLE` |

---

## 3. ⭐ MERGE / UPSERT: the heart of incremental loading

### Why it matters
In data engineering, you rarely reload a full table. You receive **changes** (new and updated rows) and must apply them:
- the row exists → **UPDATE** it
- the row is new → **INSERT** it
- (optionally) the row was deleted at the source → **DELETE** it

This is called an **upsert** (update + insert), and `MERGE` does it in one atomic statement.

```
 SOURCE (changes)           TARGET (current table)            RESULT
 id  city                   id  city                          id  city
 1   Mysore     ──match──►  1   Bangalore   → UPDATE    →     1   Mysore
 3   Coimbatore ──match──►  3   Chennai     → UPDATE    →     3   Coimbatore
 6   Pune       ──no match────────────────── → INSERT    →     6   Pune
                            2   Mumbai      (untouched)       2   Mumbai
```

### 3.1 ANSI MERGE (SQL Server, Oracle, Snowflake, BigQuery, Databricks, PostgreSQL 15+, Redshift)
```sql
MERGE INTO customers AS tgt
USING (
  -- ⚠️ Deduplicate the source first: one row per key!
  SELECT customer_id, city
  FROM (
    SELECT customer_id, city,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) AS rn
    FROM customer_updates
  ) x
  WHERE rn = 1
) AS src
ON tgt.customer_id = src.customer_id
WHEN MATCHED AND tgt.city IS DISTINCT FROM src.city THEN      -- update only when actually changed
  UPDATE SET city = src.city
WHEN NOT MATCHED THEN
  INSERT (customer_id, city) VALUES (src.customer_id, src.city);
```
**Result on our data:** customer 1 → Mysore, customer 3 → Coimbatore, customer 2 unchanged (Mumbai = Mumbai).

**Clauses:**
| Clause | Meaning |
|---|---|
| `WHEN MATCHED [AND cond] THEN UPDATE SET …` | Key exists in both |
| `WHEN MATCHED [AND cond] THEN DELETE` | e.g. the source says `op = 'D'` (a CDC delete) |
| `WHEN NOT MATCHED [BY TARGET] THEN INSERT …` | New key |
| `WHEN NOT MATCHED BY SOURCE THEN DELETE/UPDATE` | Key is in the target but missing from the source (SQL Server, Databricks, BigQuery). Used for full syncs and soft deletes. |

### 3.2 Two MERGE bugs that break production pipelines ⚠️
1. **Duplicate keys in the source:** "The MERGE statement attempted to UPDATE or DELETE the same row more than once" (SQL Server), "Cannot perform Merge as multiple source rows matched…" (Databricks). **Always dedupe the source with ROW_NUMBER.**
2. **NULL-unsafe change detection:** `WHEN MATCHED AND tgt.city <> src.city` skips changes from NULL → value or value → NULL. Use `IS DISTINCT FROM` (or `NOT (tgt.city <=> src.city)` in Spark/MySQL).

### 3.3 Upsert syntax in every database
**PostgreSQL: INSERT … ON CONFLICT** (needs a unique or primary key)
```sql
INSERT INTO customers (customer_id, customer_name, city, signup_date)
VALUES (6, 'Gita', 'Pune', '2026-03-05')
ON CONFLICT (customer_id)
DO UPDATE SET city = EXCLUDED.city;          -- EXCLUDED = the row you tried to insert
-- ON CONFLICT DO NOTHING → insert only if new (idempotent inserts)
```
**MySQL: INSERT … ON DUPLICATE KEY UPDATE**
```sql
INSERT INTO customers (customer_id, customer_name, city, signup_date)
VALUES (6, 'Gita', 'Pune', '2026-03-05')
ON DUPLICATE KEY UPDATE city = VALUES(city);     -- 8.0.20+: use a row alias: … AS new ON DUPLICATE KEY UPDATE city = new.city
-- REPLACE INTO …  deletes the old row and inserts the new one (careful: fires delete triggers, resets columns)
-- INSERT IGNORE … skips duplicates
```
**SQL Server / Oracle / Snowflake / BigQuery / Redshift:** `MERGE` (as above). Oracle has no `AS` before aliases: `MERGE INTO customers tgt USING (…) src ON (tgt.customer_id = src.customer_id)`. Note that Oracle requires the parentheses around the ON condition.

**Databricks / Delta Lake** (the most important one for your course):
```sql
MERGE INTO customers AS tgt
USING customer_changes AS src
ON tgt.customer_id = src.customer_id
WHEN MATCHED AND src.op = 'D' THEN DELETE
WHEN MATCHED THEN UPDATE SET *                  -- all columns
WHEN NOT MATCHED AND src.op <> 'D' THEN INSERT *
WHEN NOT MATCHED BY SOURCE THEN UPDATE SET tgt.is_active = false;   -- soft delete
```
PySpark:
```python
from delta.tables import DeltaTable
(DeltaTable.forName(spark, "customers").alias("t")
   .merge(src_df.alias("s"), "t.customer_id = s.customer_id")
   .whenMatchedUpdateAll()
   .whenNotMatchedInsertAll()
   .execute())
```

**Cassandra:** every `INSERT` is already an upsert (see [database-commands/nosql/cassandra/01-commands.md](database-commands/nosql/cassandra/01-commands.md)).
**MongoDB:** `updateOne(filter, {$set: …}, {upsert: true})`.

### 3.4 Idempotency (an interview favourite)
An **idempotent** pipeline gives the **same result whether it runs once or five times**. This matters because jobs get retried after failures.
| Approach | Idempotent? |
|---|---|
| `INSERT INTO target SELECT * FROM batch` | ❌ A rerun duplicates rows |
| `MERGE` on a business key | ✅ |
| `INSERT OVERWRITE … PARTITION (dt = '2026-03-01')` | ✅ Reruns replace the partition |
| `DELETE WHERE dt = X` then `INSERT` (in one transaction) | ✅ |
| `INSERT … ON CONFLICT DO NOTHING` | ✅ |

---

## 4. DCL: permissions

```sql
-- Users and roles (PostgreSQL syntax)
CREATE ROLE analyst;
CREATE ROLE etl_role;
CREATE ROLE admin_role;
CREATE USER ravi_user WITH PASSWORD '********';      -- set a real password via your secrets process
GRANT analyst TO ravi_user;

-- Grant and revoke privileges
GRANT SELECT ON employees TO analyst;
GRANT SELECT, INSERT, UPDATE ON orders TO etl_role;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO admin_role;
REVOKE INSERT ON orders FROM etl_role;
```
| Database | Specifics |
|---|---|
| PostgreSQL | Roles = users + groups; `GRANT USAGE ON SCHEMA s TO r` is also needed |
| MySQL | `CREATE USER 'u'@'%' IDENTIFIED BY '…'; GRANT SELECT ON db.* TO 'u'@'%';` |
| SQL Server | Logins (server level) + users (database level); `GRANT SELECT ON SCHEMA::dbo TO r` |
| Oracle | `GRANT CREATE SESSION TO u;` is needed before the user can log in |
| Databricks (Unity Catalog) | `GRANT USE CATALOG ON CATALOG main TO \`analysts\`; GRANT USE SCHEMA …; GRANT SELECT ON TABLE main.sales.orders TO \`analysts\`;` |
| Snowflake | Role-based: `GRANT USAGE ON WAREHOUSE wh TO ROLE analyst; GRANT SELECT ON ALL TABLES IN SCHEMA db.s TO ROLE analyst; GRANT ROLE analyst TO USER u;` |
| BigQuery | IAM roles (`roles/bigquery.dataViewer`) on a project, dataset or table; also `GRANT \`roles/bigquery.dataViewer\` ON TABLE … TO "user:…"` |

**Principle of least privilege:** give each user or service account only the permissions it needs. ETL service accounts shouldn't be admins; analysts usually need only SELECT.

---

## Common mistakes
1. UPDATE or DELETE without WHERE
2. MERGE with duplicate source keys
3. NULL-unsafe change detection (`<>`) in MERGE
4. Assuming PK/UNIQUE constraints are enforced in Snowflake, Databricks or BigQuery
5. Plain `INSERT INTO … SELECT` in retryable jobs (duplicates on rerun)
6. TRUNCATE in Oracle or MySQL expecting to roll back
7. Not listing columns in INSERT (it breaks when the table changes)

## Interview questions
1. DELETE vs TRUNCATE vs DROP?
2. What is MERGE? Write an upsert.
3. How do you upsert in PostgreSQL and MySQL without MERGE?
4. What does idempotent mean? How do you make a load idempotent?
5. Why can MERGE fail with "multiple source rows matched"?
6. Are primary keys enforced in Snowflake / Databricks?
7. What's the difference between `CREATE TABLE AS SELECT` and `INSERT INTO … SELECT`?
8. How do you copy only a table's structure?
9. What are GRANT and REVOKE?
10. What's the difference between a role and a user?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#12-ddl-dml-merge)). Rerun the sample-data script afterwards!
1. Create a table `dept_summary(dept_id, headcount, total_salary, refreshed_at)` and fill it with INSERT … SELECT.
2. Give everyone in HR a 5% raise. Check the before and after values with a SELECT.
3. Write a MERGE that upserts this source into `products`: (2, 'Mouse', 'Electronics', 900) and (5, 'Monitor', 'Electronics', 15000).
4. Write the same upsert using PostgreSQL `ON CONFLICT`.
5. Delete the duplicate row from `customer_updates`, keeping one copy.

**Next:** [13-views-transactions-acid.md](13-views-transactions-acid.md)
