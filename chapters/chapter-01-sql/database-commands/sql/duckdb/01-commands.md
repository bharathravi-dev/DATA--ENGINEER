# DuckDB Commands

> **What it is:** an **in-process OLAP** (analytics) database, "SQLite for analytics". No server: it runs inside your Python process or as one CLI binary, stores data in **columns**, uses all CPU cores, and **queries Parquet, CSV and JSON files directly**, locally or on S3/ADLS. For data engineers it's the quickest way to inspect lake files and test SQL on a laptop before running it on Spark.
> Practice data: [sample-data/postgresql.sql](../../../sample-data/postgresql.sql) runs on DuckDB after you **delete the first `DROP TABLE … CASCADE` line** (DuckDB drops one object per statement). Run it with `duckdb practice.duckdb < postgresql.sql`.

---

## 1. Install & CLI

```bash
brew install duckdb                 # or download the single binary; Python: pip install duckdb
duckdb                              # in-memory database (lost on exit)
duckdb practice.duckdb              # open/create a database file
duckdb practice.duckdb < script.sql # run a script
duckdb -c "SELECT COUNT(*) FROM 'orders.parquet'"   # one command, no database file needed
duckdb -readonly practice.duckdb    # read-only (several processes can do this at once)
duckdb -ui                          # browser-based notebook UI (recent versions)
```

### Dot-commands
| Command | Does |
|---|---|
| `.tables` | List tables |
| `.schema orders` | Show the CREATE statement |
| `.mode duckbox` / `box` / `markdown` / `csv` / `json` / `line` | Output format (`duckbox` is the default) |
| `.maxrows 100` | How many rows to print |
| `.timer on` | Show query time |
| `.read file.sql` | Run a script |
| `.output file.csv` / `.once file.csv` | Send all / only the next result to a file |
| `.help` / `.exit` | Help / quit |

```sql
SHOW TABLES;                    -- current schema
SHOW ALL TABLES;                -- every attached database and schema
DESCRIBE orders;                -- columns and types
SUMMARIZE orders;               -- min, max, distinct count, null % per column (quick profiling)
```

---

## 2. Query files directly ⭐

```sql
-- A file path in quotes works like a table
SELECT COUNT(*) FROM 'orders.parquet';
SELECT * FROM 'orders.csv' LIMIT 5;                     -- CSV dialect and types are auto-detected
DESCRIBE SELECT * FROM 'orders.csv';                    -- check what types were detected

-- Explicit reader functions give you options
SELECT * FROM read_parquet('lake/orders/*.parquet');                      -- glob: all files in a folder
SELECT * FROM read_parquet('lake/orders/**/*.parquet', hive_partitioning = true);  -- dt=…/ folders become columns
SELECT * FROM read_csv('orders.csv', header = true,
                       columns = {'order_id': 'INT', 'customer_id': 'INT', 'order_date': 'DATE',
                                  'amount': 'INT', 'status': 'VARCHAR'});         -- no guessing
SELECT * FROM read_json('events/*.json');                               -- JSON / newline-delimited JSON

-- Inspect Parquet files without reading the data
SELECT * FROM parquet_schema('orders.parquet');      -- physical + logical types
SELECT * FROM parquet_metadata('orders.parquet');    -- row groups, sizes, min/max stats per column

-- Turn files into a table or a view
CREATE TABLE orders_local AS SELECT * FROM read_parquet('lake/orders/*.parquet');
CREATE VIEW v_orders AS SELECT * FROM 'lake/orders/*.parquet';    -- reads the files on every query
```

### Cloud storage (S3 / ADLS)
```sql
-- httpfs (S3, HTTP) and azure extensions auto-load the first time you use an s3:// or az:// path
CREATE SECRET aws_creds (TYPE s3, PROVIDER credential_chain);        -- use your AWS profile/env/role (aws extension)
-- or: CREATE SECRET aws_creds (TYPE s3, KEY_ID '…', SECRET '…', REGION 'ap-south-1');

SELECT order_date, SUM(amount)
FROM read_parquet('s3://my-bucket/curated/orders/*/*.parquet', hive_partitioning = true)
WHERE order_date >= DATE '2026-03-01'          -- partition and row-group pruning: only matching files are read
GROUP BY ALL;

CREATE SECRET az_creds (TYPE azure, CONNECTION_STRING '…');            -- never commit real secrets
SELECT COUNT(*) FROM 'az://raw-container/orders/*.parquet';
```

---

## 3. Writing files: COPY

```sql
COPY orders TO 'orders.parquet' (FORMAT parquet, COMPRESSION zstd);       -- table → Parquet
COPY (SELECT * FROM orders WHERE status = 'DELIVERED') TO 'delivered.csv' (HEADER, DELIMITER ',');

-- Hive-style partitioned output: out/yr=2026/mo=3/data_0.parquet
COPY (SELECT *, year(order_date) AS yr, month(order_date) AS mo FROM orders)
TO 'out/orders' (FORMAT parquet, PARTITION_BY (yr, mo), OVERWRITE_OR_IGNORE);

COPY orders FROM 'orders.csv' (HEADER);                    -- load into an existing table
```
A common pattern: **convert CSV to Parquet** in one line: `COPY (FROM 'raw.csv') TO 'raw.parquet' (FORMAT parquet);`

---

## 4. Friendly SQL extras ⭐

```sql
SELECT * EXCLUDE (email, manager_id) FROM employees;            -- all columns but these
SELECT * REPLACE (salary // 1000 AS salary) FROM employees;     -- change one column, keep the rest
SELECT COLUMNS('.*_id') FROM orders;                            -- columns matching a regex
SELECT MAX(COLUMNS(*)) FROM orders;                             -- apply a function to every column

SELECT dept_id, COUNT(*) FROM employees GROUP BY ALL ORDER BY ALL;   -- group/order by all non-aggregated columns

-- QUALIFY: filter on a window function (top earner per department)
SELECT emp_name, dept_id, salary FROM employees
QUALIFY ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary DESC) = 1;

FROM orders;                                                    -- FROM-first: same as SELECT * FROM orders
FROM orders SELECT order_id, amount WHERE amount > 10000;

SELECT salary * 12 AS annual, annual * 0.1 AS bonus FROM employees;   -- reuse an alias in the same SELECT
SELECT arg_max(emp_name, salary) FROM employees;                -- name of the top earner (alias max_by)
SELECT * FROM customers ANTI JOIN orders USING (customer_id);   -- customers with no orders (Farhan)
SELECT * FROM jan_orders UNION ALL BY NAME SELECT * FROM feb_orders;   -- match columns by name, not position

-- PIVOT / UNPIVOT (simplified syntax; the SQL-standard style also works)
PIVOT orders ON status USING SUM(amount) GROUP BY customer_id;
UNPIVOT monthly_sales ON jan, feb, mar INTO NAME month VALUE sales;

-- Lists (1-based!), structs, maps
SELECT [1, 2, 3][1];                                      -- 1
SELECT list(emp_name ORDER BY salary DESC)[1:2] FROM employees;   -- top two names
SELECT unnest([1, 2, 3]) AS n;                            -- one row per element
SELECT [x * 10 FOR x IN [1, 2, 3]], {'city': 'Pune', 'pin': 411001} AS addr_struct;

-- Dates
SELECT date_diff('day', DATE '2026-01-01', DATE '2026-03-01'),   -- 59  (unit, start, end)
       DATE '2026-03-01' + INTERVAL 7 DAY,
       date_trunc('month', DATE '2026-03-15'),
       strftime(DATE '2026-03-15', '%Y-%m'),                      -- C-style format codes
       strptime('05/01/2026', '%d/%m/%Y');

-- Upsert and MERGE
INSERT INTO products VALUES (2, 'Mouse', 'Electronics', 900)
ON CONFLICT (product_id) DO UPDATE SET price = EXCLUDED.price;   -- needs a PK/UNIQUE constraint
MERGE INTO customers t USING customer_updates_latest s ON t.customer_id = s.customer_id   -- (1.4+)
WHEN MATCHED THEN UPDATE SET city = s.city
WHEN NOT MATCHED THEN INSERT (customer_id, city) VALUES (s.customer_id, s.city);
```

---

## 5. Python, pandas, Polars, Arrow ⭐

```python
import duckdb
import pandas as pd

# duckdb.sql() uses a shared in-memory database; connect() a file to keep tables
con = duckdb.connect("practice.duckdb")

# Query a DataFrame in scope by its variable name (no loading step)
df = pd.read_csv("orders.csv")
con.sql("SELECT status, SUM(amount) FROM df GROUP BY ALL").show()

# Results in the format you need
rel = con.sql("SELECT * FROM 'lake/orders/*.parquet' WHERE amount > 10000")
rel.df()                   # pandas DataFrame
rel.pl()                   # Polars DataFrame (Polars DataFrames can also be queried by name)
rel.fetch_arrow_table()    # PyArrow Table (zero-copy where possible)

# Parameters: ? placeholders
con.execute("SELECT * FROM orders WHERE customer_id = ?", [1]).fetchall()

# Write files straight from Python
con.sql("COPY (SELECT * FROM df) TO 'orders.parquet' (FORMAT parquet)")
con.close()
```
On Databricks you *can* `pip install duckdb` to peek at small files, but use Spark for anything that must scale or be governed.

---

## 6. Extensions & other databases

| Extension | Use |
|---|---|
| `parquet`, `json` | Built in |
| `httpfs` | `s3://`, `https://` (also GCS and R2) |
| `aws` / `azure` | AWS credential chain / `az://` and `abfss://` paths |
| `delta` | `SELECT * FROM delta_scan('s3://bucket/delta/orders');` (read Delta Lake tables) |
| `iceberg` | `SELECT * FROM iceberg_scan('<table folder or its metadata .json file>');`, or ATTACH an Iceberg REST catalog |
| `postgres`, `mysql`, `sqlite` | ATTACH another database and query/copy its tables |

```sql
INSTALL delta; LOAD delta;       -- most core extensions also auto-load on first use
SELECT extension_name, installed, loaded FROM duckdb_extensions();

ATTACH 'practice.db' AS lite (TYPE sqlite);                                  -- a SQLite file
ATTACH 'dbname=practice host=localhost user=postgres' AS pg (TYPE postgres); -- a live PostgreSQL
CREATE TABLE main.orders_copy AS SELECT * FROM pg.public.orders;             -- copy across engines
ATTACH 'other.duckdb' AS other (READ_ONLY);
```

---

## 7. DuckDB vs Spark: when to use which

| | DuckDB | Spark / Databricks |
|---|---|---|
| Runs on | One machine (your laptop, a VM, a container, a Lambda) | A cluster of many machines |
| Sweet spot | MBs to tens/hundreds of GBs | Hundreds of GBs to PBs |
| Concurrency | One writer process; built for one user/app | Many users, jobs, streaming |
| Governance | None built in (it's a library) | Unity Catalog permissions, lineage, audit |
| Good for | File inspection, local dev & unit tests of SQL, small/medium pipelines, CI checks | Production lakehouse pipelines, big joins, streaming |

**Rule of thumb:** if the data fits on one machine's disk and only one process writes it, DuckDB is usually simpler and faster. Shared, large or governed data → Spark.

---

## 8. Interview questions

| Question | Short answer |
|---|---|
| Why is DuckDB fast? | Columnar storage, vectorized execution (batches of values), parallel on all cores, and it pushes filters/column selection down into Parquet files. |
| OLAP vs OLTP: where does DuckDB fit vs SQLite? | Both are embedded. SQLite is row-based OLTP (many small reads/writes); DuckDB is columnar OLAP (scans and aggregates). |
| Can DuckDB process data bigger than RAM? | Yes for most operators (joins, aggregations, sorts spill to disk), but it's still limited to one machine. |

---

## 9. Gotchas

| Gotcha | Detail |
|---|---|
| One writer process | A `.duckdb` file opened read-write is locked; no other process can open it, not even `READ_ONLY`. Several processes can share it only if all of them open it `READ_ONLY` |
| `/` is float division | `5/2 = 2.5`; use `//` for integer division (PostgreSQL and SQLite give 2) |
| Lists are 1-based | `[10,20,30][1]` = 10 (Spark arrays are 0-based) |
| NULLs sort last in ASC | Like PostgreSQL; Spark and SQLite put them first |
| CSV auto-detection guesses | Check with `DESCRIBE`; pin types with `columns = {…}` or `all_varchar = true` |
| Views on files re-read the files | Materialize with `CREATE TABLE … AS` if you query them repeatedly |
| `duckdb.sql()` is in-memory | Tables created there vanish; use `duckdb.connect('file.duckdb')` |
| Database file versions | A file written by a newer DuckDB may not open in an older one; share data as Parquet |
| Memory | Default limit is ~80% of RAM; `SET memory_limit = '4GB'; SET threads = 4;` in shared containers |
| Not a server | No users/GRANTs; for a shared, hosted version look at MotherDuck |
