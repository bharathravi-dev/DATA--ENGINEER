# Teradata Commands

> **What it is:** a **shared-nothing MPP** enterprise data warehouse (now sold as **Teradata Vantage**, on-premises or VantageCloud). For decades it was the warehouse of banks, telecoms and retailers. Today you mostly meet it in **migration projects** that move Teradata workloads to Databricks, Snowflake, Synapse/Fabric or Redshift, so the goal is to *read* Teradata SQL and BTEQ scripts and know what each piece maps to.
> Practice data: [sample-data/postgresql.sql](../../../sample-data/postgresql.sql) is the closest (a free sandbox is available through Teradata's ClearScape Analytics Experience). Adjust it: don't rely on `DROP TABLE IF EXISTS` (most Teradata versions lack it) and drop one table per statement (in BTEQ, ignore the "does not exist" error on the first run); split each multi-row `INSERT … VALUES` into single-row INSERTs; add `PRIMARY INDEX (<id column>)` to each table.

---

## 1. Architecture in 30 seconds
```
Client → PE (Parsing Engine: parse, optimize, plan)
       → BYNET (interconnect)
       → AMPs (Access Module Processors), each owning its own slice of disk
Row placement: hash(PRIMARY INDEX value) → hash bucket → one AMP
```
- Every table is spread across **all AMPs** by the hash of its **primary index**. A query is only as fast as the **slowest (busiest) AMP**.
- Same idea as Redshift's DISTKEY or Synapse's HASH distribution.

---

## 2. Connecting & exploring
Tools: **BTEQ** (the batch/command-line client), Teradata Studio, SQL Assistant (legacy), the `teradatasql` Python driver, JDBC `jdbc:teradata://host/DATABASE=practice` (port 1025).
```sql
DATABASE practice;                    -- set the default database
HELP DATABASE practice;               -- list objects
HELP TABLE practice.orders;           -- columns
SHOW TABLE practice.orders;           -- full DDL (including the PRIMARY INDEX)
SELECT USER, CURRENT_DATE, CURRENT_TIMESTAMP;            -- no FROM needed
SELECT TableName, TableKind FROM DBC.TablesV WHERE DatabaseName = 'practice';
SELECT ColumnName, ColumnType FROM DBC.ColumnsV WHERE DatabaseName = 'practice' AND TableName = 'orders';
```

### BTEQ scripts (you'll find hundreds of these in migrations)
```
.LOGON tdprod/etl_user,password;
.SET ERROROUT STDOUT;
DATABASE practice;

DELETE FROM stg_orders;
INSERT INTO stg_orders SELECT * FROM landing_orders;
.IF ERRORCODE <> 0 THEN .QUIT 8;              -- stop the job with return code 8 on error

.EXPORT REPORT FILE = orders_report.txt;       -- write the next result set to a file
SELECT status, COUNT(*) FROM stg_orders GROUP BY status;
.EXPORT RESET;

.LOGOFF;
.QUIT 0;
```
Run with `bteq < load_orders.bteq > load_orders.log`. Dot-commands are BTEQ commands, not SQL.

---

## 3. Primary index & AMP distribution ⭐ (the core Teradata interview topic)
```sql
CREATE MULTISET TABLE practice.orders (
  order_id    INTEGER NOT NULL,
  customer_id INTEGER,
  order_date  DATE FORMAT 'YYYY-MM-DD',
  amount      DECIMAL(12,2),
  status      VARCHAR(20)
)
PRIMARY INDEX (customer_id)                           -- NUPI: decides which AMP each row goes to
PARTITION BY RANGE_N(order_date BETWEEN DATE '2024-01-01' AND DATE '2026-12-31'
                     EACH INTERVAL '1' MONTH);        -- PPI: partitions within each AMP
```
| Type | Meaning |
|---|---|
| **UPI** `UNIQUE PRIMARY INDEX (order_id)` | Unique; even distribution; single-AMP lookup returns 1 row |
| **NUPI** `PRIMARY INDEX (customer_id)` | Not unique; rows with the same value go to the same AMP (good for joins on it) |
| **NoPI** `NO PRIMARY INDEX` | Round-robin; for fast staging loads |
| **PPI** `PARTITION BY RANGE_N(…)` | Partition elimination on date filters |

- **Primary index ≠ primary key.** The PI is about *distribution and access*; the PK is a logical constraint. If you don't define a PI, the system picks one (often the PK, or else the first column), which can cause terrible skew.
- **Joins:** if both tables have the same PI on the join column, the join is AMP-local. Otherwise rows are **redistributed** or **duplicated to all AMPs** (visible in EXPLAIN).
- Secondary indexes (USI / NUSI) and **join indexes** (similar to materialized views) also exist.

**Skew check ⭐**
```sql
-- Rows per AMP for a candidate PI column
SELECT HASHAMP(HASHBUCKET(HASHROW(customer_id))) AS amp_no, COUNT(*) AS row_cnt
FROM practice.orders GROUP BY 1 ORDER BY 2 DESC;

-- Space skew per table (0% = perfectly even)
SELECT DatabaseName, TableName, SUM(CurrentPerm) AS total_bytes,
       (1 - AVG(CurrentPerm) / NULLIFZERO(MAX(CurrentPerm))) * 100 AS skew_pct
FROM DBC.TableSizeV WHERE DatabaseName = 'practice'
GROUP BY 1, 2 ORDER BY skew_pct DESC;
```

---

## 4. SET vs MULTISET tables ⭐
| | `SET` | `MULTISET` |
|---|---|---|
| Fully duplicate rows | **Not allowed** | Allowed |
| Duplicate on `INSERT … SELECT` | **Silently discarded** | Kept |
| Duplicate on single-row `INSERT … VALUES` | Error | Kept |
| Default | In Teradata session mode | In ANSI session mode |

SET tables silently dedupe, and the duplicate-row check costs CPU on NUPI tables. In migrations, a SET table means you must add **explicit dedup logic** in the target (Databricks, Snowflake etc. never drop duplicates for you).

---

## 5. Volatile & global temporary tables
```sql
-- Volatile: definition and data live only for your session (like a temp view / CTE in Spark)
CREATE VOLATILE TABLE vt_customer_revenue AS (
  SELECT customer_id, SUM(amount) AS revenue FROM practice.orders GROUP BY customer_id
) WITH DATA
PRIMARY INDEX (customer_id)
ON COMMIT PRESERVE ROWS;      -- without this, rows vanish at the end of each transaction

-- Global temporary: definition is permanent, each session sees its own private data
CREATE GLOBAL TEMPORARY TABLE practice.gt_stage_orders (
  order_id INTEGER, customer_id INTEGER, amount DECIMAL(12,2)
) ON COMMIT PRESERVE ROWS;

-- Copy a table (structure only, or with data)
CREATE TABLE practice.orders_bkp AS practice.orders WITH DATA;
CREATE TABLE practice.orders_empty AS (SELECT * FROM practice.orders) WITH NO DATA;
```

---

## 6. Teradata SQL specifics
```sql
SEL TOP 5 * FROM practice.employees ORDER BY salary DESC;     -- SEL = SELECT (also INS, UPD, DEL)
SELECT TOP 3 WITH TIES emp_name, salary FROM practice.employees ORDER BY salary DESC;
SELECT * FROM practice.orders SAMPLE 10;                       -- 10 random rows
SELECT * FROM practice.orders SAMPLE 0.25;                     -- ~25% of rows

-- QUALIFY: Teradata had it long before Snowflake/Databricks
SELECT emp_name, dept_id, salary FROM practice.employees
QUALIFY ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary DESC) = 1;

SELECT ZEROIFNULL(manager_id), NULLIFZERO(salary), COALESCE(email, 'n/a'),
       TRIM(emp_name) || ' (' || TRIM(CAST(dept_id AS VARCHAR(10))) || ')',
       INDEX(email, '@') AS at_pos, SUBSTR(email, 1, 3)
FROM practice.employees;

-- Case-specific comparison (Teradata mode compares strings case-insensitively)
SELECT * FROM practice.employees WHERE emp_name (CASESPECIFIC) = 'asha';

-- MERGE: the ON clause is expected to match the target's primary index (equality on the PI columns)
MERGE INTO practice.customers t
USING practice.stg_customers s ON t.customer_id = s.customer_id
WHEN MATCHED THEN UPDATE SET city = s.city
WHEN NOT MATCHED THEN INSERT (customer_id, customer_name, city, signup_date)
                      VALUES (s.customer_id, s.customer_name, s.city, s.signup_date);
```
Old code may also use `MINUS` (= `EXCEPT`) and legacy functions like `CSUM` / `MAVG` (rewrite as window functions). **Macros** (`CREATE MACRO` / `EXEC`) are saved, parameterized SQL.

---

## 7. Date handling ⭐
```sql
SELECT CURRENT_DATE,
       CURRENT_DATE + 7,                                    -- add days with +
       ADD_MONTHS(CURRENT_DATE, 1),
       DATE '2026-03-01' - DATE '2026-01-01' AS days,       -- 59 (an integer)
       EXTRACT(MONTH FROM CURRENT_DATE),
       TRUNC(CURRENT_DATE, 'MM'), LAST_DAY(CURRENT_DATE),
       TO_CHAR(CURRENT_DATE, 'YYYY-MM'),
       CAST('05/01/2026' AS DATE FORMAT 'DD/MM/YYYY'),      -- parse with a FORMAT phrase
       CURRENT_TIMESTAMP(0) + INTERVAL '2' HOUR;

-- DATE is stored as an integer: (year - 1900) * 10000 + month * 100 + day
SELECT CAST(DATE '2026-03-01' AS INTEGER);                  -- 1260301
```
- Comparing a DATE with a string relies on the column's FORMAT; always use `DATE 'YYYY-MM-DD'` literals.
- Old scripts sometimes do arithmetic on that integer form (`WHERE order_date > 1260000`). It breaks silently in any other database.

---

## 8. Statistics & EXPLAIN
```sql
COLLECT STATISTICS COLUMN (customer_id), COLUMN (order_date) ON practice.orders;
COLLECT STATISTICS ON practice.orders;        -- refresh every statistic already defined
HELP STATISTICS practice.orders;              -- what exists and when it was collected

DIAGNOSTIC HELPSTATS ON FOR SESSION;          -- EXPLAIN now also lists recommended stats
EXPLAIN SELECT c.customer_name, SUM(o.amount)
FROM practice.orders o JOIN practice.customers c ON c.customer_id = o.customer_id
GROUP BY 1;
```
The plan is plain English. Phrases to look for:
| Phrase | Meaning |
|---|---|
| "by way of the unique primary index" | Single-AMP, single-row: ideal |
| "all-AMPs RETRIEVE step … by way of an all-rows scan" | Full table scan |
| "redistributed by the hash code of" | Rows moved between AMPs for a join |
| "duplicated on all AMPs" | A (hopefully small) table copied to every AMP |
| "product join" | A cartesian-style join, often a missing join condition |
| "no confidence" / "high confidence" | Missing vs good statistics |

---

## 9. Load & export utilities (high level)
| Utility | What it does |
|---|---|
| **FastLoad** | Very fast bulk load into an **empty** table only |
| **MultiLoad** | Batch INSERT/UPDATE/DELETE/UPSERT into populated tables |
| **TPump** | Continuous row-level loading (near real time) |
| **FastExport** | Fast bulk export to files |
| **TPT** (Teradata Parallel Transporter) | The modern unified tool (`tbuild -f job.tpt`); its LOAD, UPDATE, STREAM and EXPORT operators replace the four above |

Newer Vantage versions also read S3/ADLS/GCS directly (`READ_NOS`, foreign tables).

---

## 10. Migrating Teradata to the cloud ⭐
| Teradata | Databricks / Snowflake / Synapse equivalent |
|---|---|
| Primary index | Liquid clustering / Z-ORDER; Snowflake clustering key; Synapse `HASH` distribution |
| PPI | Partitioning or clustering on the date column |
| SET table | Explicit dedup (`ROW_NUMBER()`, `MERGE`) |
| Volatile tables | Temp views, CTEs, or Snowflake temporary tables |
| BTEQ scripts + `.IF ERRORCODE` | Notebooks + Databricks Workflows / Airflow / dbt, with real error handling |
| FastLoad / MultiLoad / TPT | `COPY INTO`, Auto Loader, Snowpipe, ADF |
| `COLLECT STATISTICS` | `ANALYZE TABLE` (Databricks) or automatic (Snowflake) |
| Case-insensitive string compare | Explicit `LOWER()`/`UPPER()` or a case-insensitive collation |
| Macros, stored procedures | Views, SQL UDFs, stored procedures, or pipeline code |

Code-conversion tools exist (e.g. Databricks Lakebridge, Snowflake SnowConvert, AWS SCT), but plan to **validate** every table: row counts, sums of numeric columns and checksums per partition, compared between the old and new systems.

---

## 11. Interview questions
| Question | Short answer |
|---|---|
| Primary index vs primary key? | PI = physical distribution/access path; PK = logical uniqueness rule |
| What causes skew and how do you fix it? | A low-cardinality or NULL-heavy PI; choose a more unique PI (check with `HASHAMP`) |
| SET vs MULTISET? | SET rejects/discards full-row duplicates; MULTISET allows them |
| What do you check first in EXPLAIN? | Redistribution/duplication steps, product joins, and "no confidence" (missing stats) |

---

## 12. Gotchas
| Gotcha | Detail |
|---|---|
| SET tables drop duplicates silently | Row counts differ after migration if you don't replicate the dedup |
| Case-insensitive comparisons | `'a' = 'A'` is **true** in Teradata mode; false in Spark, Snowflake, BigQuery |
| No PI given | The system picks one, possibly a skewed column |
| ON COMMIT DELETE ROWS | A volatile table without `ON COMMIT PRESERVE ROWS` loses its rows after each statement in Teradata mode |
| Integer dates | `CAST(date AS INTEGER)` gives `1260301`; old code may depend on it |
| FastLoad needs an empty table | And no secondary indexes or triggers |
| Teradata vs ANSI session mode | Changes transaction behaviour (auto-commit vs explicit COMMIT), case sensitivity and the SET/MULTISET default |
