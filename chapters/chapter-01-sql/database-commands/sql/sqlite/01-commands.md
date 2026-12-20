# SQLite Commands

> **What it is:** a small **embedded** SQL database. No server: the whole database is **one file**, read and written through a library that ships with Python (`import sqlite3`), phones and browsers. In data engineering you'll meet it as a **local test database**, a source file someone hands you, and the metadata DB of quick local setups (e.g. `airflow standalone`, not for production).
> Practice data: [sample-data/postgresql.sql](../../../sample-data/postgresql.sql) works on SQLite after you **delete the first `DROP TABLE … CASCADE` line** (SQLite drops one table per statement and has no CASCADE). Dates load as TEXT, which is normal in SQLite (see section 3).

---

## 1. The sqlite3 CLI

```bash
sqlite3 practice.db                          # open (creates the file if it doesn't exist)
sqlite3 practice.db < postgresql.sql         # run a script
sqlite3 practice.db "SELECT COUNT(*) FROM employees;"          # run one statement
sqlite3 -header -csv practice.db "SELECT * FROM orders;" > orders.csv   # quick export
```

### Dot-commands (start with a dot; no semicolon)
| Command | Does |
|---|---|
| `.tables` | List tables (and views) |
| `.schema orders` | Show the CREATE statement(s) |
| `.indexes orders` | List indexes on a table |
| `.headers on` | Show column names |
| `.mode box` / `table` / `column` / `markdown` / `csv` / `json` / `line` | Output format (`box` is the easiest to read) |
| `.nullvalue NULL` | Print NULLs visibly (by default they're blank) |
| `.timer on` | Show query time |
| `.eqp on` | Print the query plan before each query |
| `.read file.sql` | Run a script |
| `.output file.csv` / `.once file.csv` | Send all / only the next result to a file |
| `.import --csv data.csv t` | Load a CSV (section 6) |
| `.dump [table]` | Print SQL that recreates the database / table |
| `.backup bak.db` | Online backup to another file |
| `.help` / `.quit` | Help / exit |

---

## 2. Exploring with SQL

```sql
SELECT sqlite_version();

-- The catalog: one table holds every object (sqlite_master is the old name)
SELECT type, name, sql FROM sqlite_schema WHERE type IN ('table', 'view', 'index');

PRAGMA table_info(employees);        -- cid, name, declared type, notnull, default, pk
PRAGMA index_list(orders);           -- indexes on a table

EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id = 1;
-- SCAN orders                                          → full table scan
-- SEARCH orders USING INDEX idx_orders_customer (…)    → index used
```
**Hierarchy:** there is no server, user or schema layer. A file is a database (called `main`). You can `ATTACH` more files and refer to them as `alias.table` (section 6).

---

## 3. Type affinity: dynamic typing ⭐

SQLite stores each **value** with its own type (a *storage class*): `NULL`, `INTEGER`, `REAL`, `TEXT` or `BLOB`. The column's declared type is only a **preference** (its *affinity*), worked out from the type name:

| Declared type contains | Affinity | Examples |
|---|---|---|
| `INT` | INTEGER | `INT`, `INTEGER`, `BIGINT` |
| `CHAR`, `CLOB`, `TEXT` | TEXT | `VARCHAR(50)`, `TEXT` |
| `BLOB`, or no type at all | BLOB | `BLOB` |
| `REAL`, `FLOA`, `DOUB` | REAL | `REAL`, `DOUBLE` |
| anything else | NUMERIC | `DECIMAL(10,2)`, `BOOLEAN`, `DATE` |

```sql
CREATE TABLE t (a INT, b VARCHAR(3));
INSERT INTO t VALUES ('12', 'much too long'), ('abc', 1);
SELECT a, typeof(a), b, typeof(b) FROM t;
-- 12   integer   much too long  text      ← '12' converted; VARCHAR(3) length NOT enforced
-- abc  text      1              text      ← 'abc' stored as text in an INT column, no error

-- STRICT tables (3.37+) give real type checking
CREATE TABLE t_strict (a INT, b TEXT) STRICT;
INSERT INTO t_strict VALUES ('abc', 'x');   -- Error: cannot store TEXT value in INT column
```
- **No DATE/TIMESTAMP type.** Store dates as ISO-8601 text (`'2026-03-01'`) so that text order = date order.
- **No BOOLEAN type.** `TRUE`/`FALSE` are just `1`/`0`.
- `INTEGER PRIMARY KEY` (exactly that spelling) makes the column an alias for the internal `rowid`, so it auto-fills. Add `AUTOINCREMENT` only if ids must never be reused.

---

## 4. SQLite-specific SQL

```sql
-- Dates are text + functions with "modifiers"
SELECT date('now'),
       date('2026-03-01', '+7 days'),                        -- 2026-03-08
       date('2026-03-15', 'start of month'),                 -- 2026-03-01
       date('2026-03-15', 'start of month', '+1 month', '-1 day'),   -- last day of month
       strftime('%Y-%m', '2026-03-15'),                      -- 2026-03
       julianday('2026-03-01') - julianday('2026-01-01'),    -- 59.0 (days between)
       unixepoch('2026-01-01');                              -- epoch seconds (3.38+)

-- Strings and NULLs
SELECT 'a' || 'b', substr('hello', 2, 3), instr('hello', 'l'), ifnull(NULL, 0),
       iif(salary > 100000, 'high', 'normal'),               -- iif (3.32+)
       printf('%.2f', 3.14159)
FROM employees;
SELECT dept_id, group_concat(emp_name, ', ') FROM employees GROUP BY dept_id;

-- Upsert (3.24+) and RETURNING (3.35+)
INSERT INTO products VALUES (2, 'Mouse', 'Electronics', 900)
ON CONFLICT (product_id) DO UPDATE SET price = excluded.price
RETURNING *;
INSERT OR IGNORE  INTO products VALUES (2, 'Mouse', 'Electronics', 900);  -- skip on conflict
INSERT OR REPLACE INTO products VALUES (2, 'Mouse', 'Electronics', 900);  -- DELETES then inserts the row

-- JSON is built in (3.38+)
SELECT '{"user":{"city":"Pune"}}' ->> '$.user.city';          -- Pune
SELECT json_extract('{"tags":["a","b"]}', '$.tags[1]');        -- b
SELECT value FROM json_each('[1,2,3]');                         -- one row per element

-- Window functions (3.25+), FILTER (3.30+), NULLS LAST (3.30+), RIGHT/FULL JOIN (3.39+)
SELECT emp_name, RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) AS rnk FROM employees;
SELECT COUNT(*) FILTER (WHERE status = 'DELIVERED') FROM orders;
SELECT * FROM employees ORDER BY dept_id NULLS LAST;
```
Not available: `ILIKE`, `QUALIFY`, stored procedures, `GRANT`/users, `TRUNCATE` (use `DELETE FROM t;`).

---

## 5. PRAGMAs (settings and maintenance)

```sql
PRAGMA foreign_keys = ON;        -- ⚠️ OFF by default, and it's per connection: set it every time you connect
PRAGMA foreign_key_check;        -- list existing rows that break a foreign key
PRAGMA journal_mode = WAL;       -- write-ahead log: readers don't block the writer (persists in the file)
PRAGMA busy_timeout = 5000;      -- wait up to 5 s instead of failing with "database is locked"
PRAGMA synchronous = NORMAL;     -- common with WAL: faster, still safe against app crashes
PRAGMA integrity_check;          -- returns 'ok' if the file is healthy

ANALYZE;                         -- gather statistics for the planner
VACUUM;                          -- rebuild the file and reclaim free space
VACUUM INTO 'backup.db';         -- write a compact copy (a simple backup, 3.27+)
```

---

## 6. ATTACH, import & export

```sql
-- Work across files
ATTACH DATABASE 'archive.db' AS arc;
CREATE TABLE arc.cancelled_orders AS SELECT * FROM orders WHERE status = 'CANCELLED';
SELECT COUNT(*) FROM arc.cancelled_orders;
DETACH DATABASE arc;
```
```text
-- CSV import (in the CLI)
.import --csv orders.csv orders_raw            -- new table: the first row becomes the column names
.import --csv --skip 1 orders.csv orders       -- existing table: skip the header row

-- CSV export
.headers on
.mode csv
.once orders_out.csv
SELECT * FROM orders;
```
⚠️ An imported CSV gives **empty strings, not NULLs**, for empty fields, and a table created by `.import` has no useful declared types. For clean types, create the table first, then import with `--skip 1`, then fix blanks: `UPDATE t SET amt = NULL WHERE amt = '';`.

---

## 7. Python sqlite3 (standard library) ⭐

```python
import sqlite3
import pandas as pd

con = sqlite3.connect("practice.db")            # ":memory:" for a throwaway in-memory DB
con.execute("PRAGMA foreign_keys = ON")
con.row_factory = sqlite3.Row                   # rows behave like dicts: row["emp_name"]

# Always use ? placeholders (never f-strings): avoids SQL injection and quoting bugs
rows = con.execute("SELECT emp_name, salary FROM employees WHERE dept_id = ?", (1,)).fetchall()

# "with con:" commits on success and rolls back on error. It does NOT close the connection.
with con:
    con.executemany("INSERT INTO logins VALUES (?, ?)", [(9, "2026-03-07"), (9, "2026-03-08")])

con.executescript(open("setup.sql").read())     # run a whole .sql file

# pandas round trip
df = pd.read_sql_query("SELECT * FROM orders", con)
df.to_sql("orders_copy", con, if_exists="replace", index=False)

con.close()
```
**Spark read (small files only):** `jdbc:sqlite:/path/to/practice.db`, driver `org.sqlite.JDBC` (the xerial `sqlite-jdbc` jar). The file must be readable from every executor, so for anything non-trivial, export to Parquet/CSV first.

---

## 8. Limited ALTER TABLE

| Supported | Not supported |
|---|---|
| `ALTER TABLE t RENAME TO t2` | Change a column's type |
| `ALTER TABLE t RENAME COLUMN a TO b` (3.25+) | Add/drop a constraint (PK, FK, CHECK, UNIQUE) |
| `ALTER TABLE t ADD COLUMN c TEXT DEFAULT 'x'` (no PK/UNIQUE; constant default) | |
| `ALTER TABLE t DROP COLUMN c` (3.35+; not if the column is a key or indexed) | |

For anything else, rebuild the table:
```sql
PRAGMA foreign_keys = OFF;
BEGIN;
CREATE TABLE orders_new (order_id INTEGER PRIMARY KEY, customer_id INT NOT NULL, amount REAL);
INSERT INTO orders_new SELECT order_id, customer_id, amount FROM orders;
DROP TABLE orders;
ALTER TABLE orders_new RENAME TO orders;
COMMIT;
PRAGMA foreign_keys = ON;
-- then recreate indexes, triggers and views that pointed at the old table
```

---

## 9. Interview questions

| Question | Short answer |
|---|---|
| When would you use SQLite instead of PostgreSQL? | Single-user/embedded/local storage, tests, small tools. Not for many concurrent writers or network access. |
| What is type affinity? | The declared column type is only a preference; each value carries its own storage class. Use `STRICT` tables for real type checking. |
| Why didn't my foreign key stop a bad insert? | Foreign keys are off by default; run `PRAGMA foreign_keys = ON` on every connection. |
| How does SQLite handle concurrency? | Many readers, **one writer at a time** (a database-level lock). WAL mode lets reads continue during a write. |

---

## 10. Gotchas

| Gotcha | Detail |
|---|---|
| Dynamic typing | `'abc'` can sit in an INT column; `VARCHAR(n)` length is never checked |
| Foreign keys off by default | `PRAGMA foreign_keys = ON` per connection |
| Integer division | `5/2 = 2`; write `5/2.0` or `CAST(x AS REAL)` |
| Lenient `CAST` | `CAST('12abc' AS INTEGER)` = 12 and `CAST('abc' AS INTEGER)` = 0 (no error, no NULL) |
| `LIKE` is case-insensitive | For ASCII letters; `=` is case-sensitive; `GLOB` is a case-sensitive pattern match |
| Double quotes fall back to strings | `SELECT "no_such_col" FROM t` returns the text `no_such_col` instead of an error (in most builds). Use single quotes for strings |
| Bare columns in GROUP BY | `SELECT dept_id, emp_name, MAX(salary) … GROUP BY dept_id` runs (other databases reject it) |
| NULLs sort first in ASC | Same as Spark; opposite of PostgreSQL |
| `INSERT OR REPLACE` | Deletes the old row first, so columns you didn't supply go back to their defaults/NULL (use `ON CONFLICT … DO UPDATE` instead) |
| "database is locked" | Another connection is writing; use WAL + `busy_timeout`, keep write transactions short |
| Network drives | Don't put the file on NFS/SMB shares; file locking is unreliable there |
