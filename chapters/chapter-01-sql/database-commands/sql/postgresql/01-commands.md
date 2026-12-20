# PostgreSQL Commands

> **What it is:** an open-source, standards-compliant relational database. It's the best database for learning SQL, and very common as an application (OLTP) database, so you'll often **extract from it** (JDBC, CDC with Debezium).
> **Related:** Amazon Redshift, Aurora PostgreSQL, Azure Database for PostgreSQL, Google Cloud SQL / AlloyDB, Supabase and Neon are all Postgres-based or Postgres-compatible.
> Practice data: [sample-data/postgresql.sql](../../../sample-data/postgresql.sql)

---

## 1. psql: the command-line client

```bash
psql -h localhost -p 5432 -U postgres -d practice     # connect
psql -d practice -f script.sql                         # run a file
psql -d practice -c "SELECT COUNT(*) FROM employees;"  # run one command
```

### Meta-commands (start with a backslash; no semicolon needed)
| Command | Does |
|---|---|
| `\l` | List databases |
| `\c dbname` | Connect to another database |
| `\dn` | List schemas |
| `\dt` / `\dt schema.*` | List tables |
| `\d tablename` | Describe a table (columns, indexes, constraints) |
| `\d+ tablename` | Describe with size and storage details |
| `\dv` / `\dm` / `\di` / `\df` | List views / materialized views / indexes / functions |
| `\du` | List roles/users |
| `\x` | Toggle expanded output (one column per line; great for wide rows) |
| `\timing` | Show the execution time of each query |
| `\i file.sql` | Run a file |
| `\copy t TO 'file.csv' CSV HEADER` | Export to a **local** file (runs on the client) |
| `\e` | Open the last query in an editor |
| `\?` / `\h SELECT` | Help for meta-commands / SQL syntax |
| `\q` | Quit |

---

## 2. Databases, schemas, tables

```sql
CREATE DATABASE practice;
DROP DATABASE IF EXISTS practice;

CREATE SCHEMA IF NOT EXISTS sales;
SET search_path TO sales, public;        -- which schemas to search for unqualified names
SHOW search_path;

-- List tables with SQL (works in any client)
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema');

-- Columns of a table
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'employees'
ORDER BY ordinal_position;
```
**Hierarchy:** cluster (server) → database → schema → table. A query can't join across databases (without extensions such as `dblink` / `postgres_fdw`), but it can join across schemas.

---

## 3. Data types worth knowing
| Type | Notes |
|---|---|
| `INT`, `BIGINT`, `SMALLINT` | — |
| `NUMERIC(p,s)` | Exact decimal (money) |
| `TEXT`, `VARCHAR(n)` | TEXT has no length limit; performance is the same as VARCHAR |
| `BOOLEAN` | `TRUE`/`FALSE`/`NULL` |
| `DATE`, `TIMESTAMP`, `TIMESTAMPTZ`, `INTERVAL` | Prefer `TIMESTAMPTZ` for events |
| `UUID` | `gen_random_uuid()` |
| `JSON`, **`JSONB`** | JSONB = binary, indexable; use it |
| `ARRAY` | `INT[]`, `TEXT[]` |
| `SERIAL` / `GENERATED ALWAYS AS IDENTITY` | Auto-increment |

---

## 4. PostgreSQL-specific SQL features

```sql
-- Cast shorthand
SELECT '2026-01-05'::date, '42'::int;

-- Case-insensitive LIKE and regex
SELECT emp_name FROM employees WHERE emp_name ILIKE 'a%';
SELECT emp_name FROM employees WHERE emp_name ~ '^[AP]';      -- regex (case-sensitive); ~* insensitive

-- DISTINCT ON: first row per group (top earner per department)
SELECT DISTINCT ON (dept_id) dept_id, emp_name, salary
FROM employees
WHERE dept_id IS NOT NULL
ORDER BY dept_id, salary DESC;

-- FILTER clause for conditional aggregation
SELECT COUNT(*) FILTER (WHERE status = 'DELIVERED') AS delivered FROM orders;

-- RETURNING: get rows back from INSERT/UPDATE/DELETE
UPDATE products SET price = price * 1.1 WHERE category = 'Furniture' RETURNING product_name, price;

-- Upsert
INSERT INTO products VALUES (2, 'Mouse', 'Electronics', 900)
ON CONFLICT (product_id) DO UPDATE SET price = EXCLUDED.price;

-- generate_series: numbers or dates
SELECT generate_series(DATE '2026-03-01', DATE '2026-03-07', INTERVAL '1 day')::date AS day;

-- String aggregation and arrays
SELECT dept_id, STRING_AGG(emp_name, ', ' ORDER BY emp_name), ARRAY_AGG(emp_id)
FROM employees GROUP BY dept_id;

-- LATERAL join (a per-row subquery)
SELECT c.customer_name, x.order_id
FROM customers c
LEFT JOIN LATERAL (SELECT order_id FROM orders o WHERE o.customer_id = c.customer_id
                   ORDER BY order_date DESC LIMIT 1) x ON TRUE;

-- Date math
SELECT AGE(DATE '2026-11-29', DATE '2018-03-15');   -- 8 years 8 mons 14 days
SELECT DATE '2026-03-01' - DATE '2026-01-01';       -- 59 (days)
```

### JSONB
```sql
CREATE TABLE events (id SERIAL PRIMARY KEY, payload JSONB);
INSERT INTO events (payload) VALUES
  ('{"user": {"id": 1, "city": "Pune"}, "action": "click", "tags": ["a","b"]}');

SELECT payload->'user'->>'city' AS city,             -- ->  returns JSON, ->> returns text
       payload->>'action'       AS action,
       jsonb_array_length(payload->'tags') AS n_tags
FROM events
WHERE payload @> '{"action": "click"}';              -- containment (indexable with GIN)

CREATE INDEX idx_events_payload ON events USING GIN (payload);
```

---

## 5. Indexes
```sql
CREATE INDEX idx_orders_customer ON orders (customer_id);
CREATE INDEX idx_orders_cust_date ON orders (customer_id, order_date DESC);
CREATE UNIQUE INDEX idx_emp_email ON employees (email);
CREATE INDEX idx_emp_lower_email ON employees (LOWER(email));          -- expression index
CREATE INDEX idx_orders_open ON orders (order_date) WHERE status <> 'DELIVERED';   -- partial index
CREATE INDEX CONCURRENTLY idx_x ON orders (status);                    -- no long write lock (production)
DROP INDEX IF EXISTS idx_x;
```
Index types: B-tree (default), Hash, GIN (JSONB, arrays, full text), GiST, BRIN (huge, naturally ordered tables like logs).

---

## 6. Admin & monitoring
```sql
-- What's running right now?
SELECT pid, usename, state, query_start, LEFT(query, 80) AS query
FROM pg_stat_activity
WHERE state <> 'idle';

SELECT pg_cancel_backend(12345);      -- cancel the query
SELECT pg_terminate_backend(12345);   -- kill the connection

-- Sizes
SELECT pg_size_pretty(pg_database_size('practice'));
SELECT pg_size_pretty(pg_total_relation_size('orders'));   -- table + indexes

-- Largest tables
SELECT relname, pg_size_pretty(pg_total_relation_size(relid)) AS size
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC LIMIT 10;

-- Maintenance
ANALYZE orders;            -- refresh statistics for the optimizer
VACUUM orders;             -- reclaim space from dead rows (MVCC leaves old versions)
VACUUM FULL orders;        -- rewrite the table (locks it!)

-- Locks / blocking
SELECT * FROM pg_locks WHERE NOT granted;

SELECT version();
```
**MVCC note:** an UPDATE in PostgreSQL writes a **new row version**; the old one stays until VACUUM removes it. Autovacuum does this automatically. Heavy update workloads cause "bloat".

---

## 7. Users & permissions
```sql
CREATE ROLE analyst NOLOGIN;
CREATE ROLE etl_user LOGIN PASSWORD '********';   -- use a real secret
GRANT analyst TO etl_user;

GRANT CONNECT ON DATABASE practice TO analyst;
GRANT USAGE ON SCHEMA public TO analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO analyst;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO analyst;   -- future tables too
REVOKE SELECT ON employees FROM analyst;
```

---

## 8. Import / export
```sql
-- Server-side (the file must be on the DB server; needs privileges)
COPY orders TO '/tmp/orders.csv' WITH (FORMAT csv, HEADER true);
COPY orders FROM '/tmp/orders.csv' WITH (FORMAT csv, HEADER true);
```
```bash
# Client-side from psql (the file is on YOUR machine)
psql -d practice -c "\copy orders TO 'orders.csv' CSV HEADER"

# Backup / restore
pg_dump -d practice -F c -f practice.dump          # custom format
pg_restore -d practice_copy practice.dump
pg_dump -d practice -s > schema_only.sql           # schema only
```

---

## 9. CDC & replication (data engineering)
- **Logical replication / logical decoding** streams row changes from the WAL (write-ahead log).
- **Debezium** reads them through a replication slot and publishes to Kafka. This is the standard way to stream Postgres changes into a lakehouse.
- Requirements: `wal_level = logical`, a replication slot, and a publication: `CREATE PUBLICATION dbz FOR TABLE orders;`.
- ⚠️ An unused replication slot keeps WAL forever and fills the disk. Monitor `pg_replication_slots`.

---

## 10. Gotchas
| Gotcha | Detail |
|---|---|
| Unquoted identifiers are lowercased | `CREATE TABLE MyTable` creates `mytable`; `"MyTable"` must then always be quoted |
| Integer division | `5/2 = 2` |
| NULLs sort last in ASC | Opposite of MySQL / SQL Server / Spark |
| `TEXT` vs `VARCHAR` | No performance difference |
| CTEs before v12 | Always materialized (an optimization fence) |
| `COUNT(*)` is slow on big tables | MVCC must check visibility; use `pg_class.reltuples` for estimates |

**Spark read:** `jdbc:postgresql://host:5432/practice`, driver `org.postgresql.Driver`.
