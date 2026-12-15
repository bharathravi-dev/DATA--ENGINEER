# 14: Databases from Python

> Connects Chapter 1 (SQL) with Python. Examples use **sqlite3** (built into Python, no server needed), and the same ideas apply to PostgreSQL, MySQL, SQL Server and Snowflake drivers.

## What you'll learn
- The DB-API pattern: connect → cursor → execute → fetch → commit → close
- ⭐ Parameterized queries (and why string formatting causes SQL injection)
- Bulk inserts with `executemany`, and batching
- Transactions, commit/rollback, idempotent upserts
- Drivers for PostgreSQL / MySQL / SQL Server / Oracle / Snowflake, and connection strings
- Clients for graph (Neo4j), vector (Qdrant, pgvector), time-series and NewSQL databases
- SQLAlchemy (engines, connection pooling) and pandas `read_sql` / `to_sql`
- Patterns: watermark extraction, staging tables, chunked reads

---

## 1. The DB-API pattern with sqlite3

```python
>>> import sqlite3
>>> conn = sqlite3.connect(":memory:")       # ":memory:" = a temporary in-RAM database; or a file path like "output/shop.db"
>>> cur = conn.cursor()
>>> _ = cur.execute("""
...     CREATE TABLE orders (
...         order_id    INTEGER PRIMARY KEY,
...         customer_id INTEGER NOT NULL,
...         amount      INTEGER,
...         status      TEXT
...     )""")
>>> _ = cur.execute("INSERT INTO orders VALUES (1, 1, 60800, 'DELIVERED')")
>>> conn.commit()                              # make it permanent
>>> cur.execute("SELECT * FROM orders").fetchall()
[(1, 1, 60800, 'DELIVERED')]
```
| Step | Method |
|---|---|
| Connect | `driver.connect(...)` |
| Run SQL | `cur.execute(sql, params)` |
| Many rows | `cur.executemany(sql, list_of_params)` |
| Fetch | `fetchone()`, `fetchmany(n)`, `fetchall()`, or iterate over the cursor |
| Save | `conn.commit()` (or `conn.rollback()`) |
| Clean up | `conn.close()` (use context managers) |

---

## 2. ⭐ Parameterized queries: never format SQL strings

```python
>>> user_input = "1 OR 1=1"                       # imagine this came from a file, an API or a user
>>> unsafe_sql = f"SELECT COUNT(*) FROM orders WHERE customer_id = {user_input}"
>>> cur.execute(unsafe_sql).fetchone()           # ❌ SQL INJECTION: the condition is now always true
(1,)
>>> cur.execute("SELECT COUNT(*) FROM orders WHERE customer_id = ?", (user_input,)).fetchone()   # ✅ the value is passed separately
(0,)
```
With parameters, the driver sends the value **separately from the SQL text**, so it can never change the query's structure. Parameters also handle quoting (`O'Brien`), types and dates for you, and let the database reuse query plans.

**Placeholder styles differ by driver:**
| Driver | Placeholder |
|---|---|
| sqlite3 | `?` or `:name` |
| psycopg (PostgreSQL), mysql-connector, PyMySQL | `%s` or `%(name)s` |
| pyodbc (SQL Server) | `?` |
| oracledb | `:1` or `:name` |
| snowflake-connector | `%s` (default) or `?` / `:1` (qmark style) |

⚠️ `%s` in psycopg is **not** Python string formatting. Pass the values as the second argument: `cur.execute("... WHERE id = %s", (5,))`.
⚠️ Placeholders work for **values only**, not for table or column names. If you must build identifiers dynamically, check them against an allow-list (or use `psycopg.sql.Identifier`).

---

## 3. Bulk inserts & reading results

```python
>>> import csv
>>> with open("practice-data/products.csv", newline="", encoding="utf-8") as f:
...     products = [(int(r["product_id"]), r["product_name"], r["category"], int(r["price"]))
...                 for r in csv.DictReader(f)]
...
>>> _ = cur.execute("CREATE TABLE products (product_id INTEGER PRIMARY KEY, product_name TEXT, category TEXT, price INTEGER)")
>>> _ = cur.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)    # one call, many rows
>>> conn.commit()
>>> cur.execute("SELECT category, COUNT(*), SUM(price) FROM products GROUP BY category ORDER BY category").fetchall()
[('Electronics', 2, 60800), ('Furniture', 2, 19000)]
```
Rows as dicts (handy for JSON):
```python
>>> conn.row_factory = sqlite3.Row
>>> cur2 = conn.cursor()
>>> row = cur2.execute("SELECT * FROM products WHERE price > ?", (10000,)).fetchone()
>>> dict(row)
{'product_id': 1, 'product_name': 'Laptop', 'category': 'Electronics', 'price': 60000}
```
**Large result sets:** iterate over the cursor, or use `fetchmany(10_000)` in a loop, instead of `fetchall()`, so memory stays flat.

**Bulk-load speed by database** (for millions of rows, row-by-row INSERTs are slow):
| Database | Fast path from Python |
|---|---|
| PostgreSQL | `COPY ... FROM STDIN` (psycopg `cursor.copy()`), or `execute_values` |
| MySQL | `LOAD DATA LOCAL INFILE`, or multi-row `executemany` |
| SQL Server | `pyodbc` with `cursor.fast_executemany = True`, or `bcp` |
| Snowflake | `write_pandas()` / PUT + `COPY INTO` from a stage |
| BigQuery | Load jobs from GCS files (`client.load_table_from_uri`) |
| Delta / Databricks | Don't insert from Python: write files and use Spark / COPY INTO / Auto Loader |

---

## 4. Transactions & idempotent upserts

```python
>>> conn.row_factory = None
>>> try:
...     with conn:                                         # sqlite3: `with conn` commits on success, rolls back on error
...         _ = conn.execute("INSERT INTO orders VALUES (2, 2, 800, 'DELIVERED')")
...         _ = conn.execute("INSERT INTO orders VALUES (1, 1, 999, 'DUPLICATE')")   # primary key clash → error
... except sqlite3.IntegrityError as e:
...     print("rolled back:", e)
...
rolled back: UNIQUE constraint failed: orders.order_id
>>> conn.execute("SELECT COUNT(*) FROM orders").fetchone()       # order 2 was rolled back too: all or nothing
(1,)
```
**Upsert** (insert or update) makes reruns safe (Chapter 1, file 12):
```python
>>> upsert = """
... INSERT INTO orders (order_id, customer_id, amount, status) VALUES (?, ?, ?, ?)
... ON CONFLICT(order_id) DO UPDATE SET amount = excluded.amount, status = excluded.status
... """
>>> batch = [(1, 1, 60800, "DELIVERED"), (2, 2, 800, "DELIVERED"), (7, 1, 7000, "SHIPPED")]
>>> with conn:
...     _ = conn.executemany(upsert, batch)
...
>>> with conn:
...     _ = conn.executemany(upsert, batch)                       # run it AGAIN: no duplicates (idempotent)
...
>>> conn.execute("SELECT COUNT(*), SUM(amount) FROM orders").fetchone()
(3, 68600)
>>> conn.close()
```

---

## 5. Drivers & connection strings (other databases)

| Database | Package | Connect |
|---|---|---|
| PostgreSQL | `psycopg` (v3) / `psycopg2` | `psycopg.connect("postgresql://user:pwd@host:5432/db")` |
| MySQL | `mysql-connector-python` / `PyMySQL` | `mysql.connector.connect(host=…, user=…, password=…, database=…)` |
| SQL Server | `pyodbc` / `pymssql` | `pyodbc.connect("DRIVER={ODBC Driver 18 for SQL Server};SERVER=host;DATABASE=db;UID=…;PWD=…;Encrypt=yes")` |
| Oracle | `oracledb` | `oracledb.connect(user=…, password=…, dsn="host:1521/service")` |
| Snowflake | `snowflake-connector-python` | `snowflake.connector.connect(account=…, user=…, authenticator=…, warehouse=…, database=…)` |
| BigQuery | `google-cloud-bigquery` | `bigquery.Client(project=…)`, then `client.query(sql).result()` |
| Databricks SQL | `databricks-sql-connector` | `sql.connect(server_hostname=…, http_path=…, access_token=…)` |
| MongoDB | `pymongo` | `MongoClient(uri)["practice"]["orders"].find({...})` |
| Cassandra | `cassandra-driver` | `Cluster(["host"]).connect("practice").execute(...)` |
| Redis | `redis` | `redis.Redis(host=…).zincrby("board", 100, "u1")` |
| Neo4j (graph) | `neo4j` | `GraphDatabase.driver("neo4j://host:7687", auth=(user, pwd)).execute_query("MATCH (c:Customer {customer_id: $id}) RETURN c.name", id=1)` |
| Qdrant (vector) | `qdrant-client` | `QdrantClient(url="http://host:6333").query_points("dishes", query=[0.1, 0.95, 0.05], limit=3)` |
| PostgreSQL + pgvector (vector) | `psycopg` (add `pgvector` to pass numpy arrays) | `cur.execute("SELECT name FROM dishes ORDER BY embedding <=> %s::vector LIMIT 3", ("[0.1,0.95,0.05]",))` |
| TimescaleDB (time-series) | `psycopg` (it is a PostgreSQL extension) | `cur.execute("SELECT time_bucket('1 hour', ts) AS hr, count(*) FROM events GROUP BY hr")` |
| CockroachDB, YugabyteDB (NewSQL) | `psycopg` (they speak the PostgreSQL protocol) | `psycopg.connect("postgresql://user:pwd@host:26257/db")` (26257 is CockroachDB's default port) |

PostgreSQL example (psycopg 3):
```python
import os, psycopg

with psycopg.connect(os.environ["PG_DSN"]) as conn:          # commits on success, rolls back on error
    with conn.cursor() as cur:
        cur.execute("SELECT order_id, amount FROM orders WHERE status = %s AND amount > %s",
                    ("DELIVERED", 10000))
        for order_id, amount in cur:                         # stream the rows
            print(order_id, amount)
```
**Credentials** come from env vars or a secret manager (file 11). Prefer IAM / Entra ID token auth where the database supports it.

### Graph and vector databases from Python

They are not DB-API drivers, but the rule from section 2 still holds: **values go in as parameters**, never pasted into the query text. Cypher has injection too.

Neo4j: customers who ordered from the same restaurants as customer 1 (exercise N5 in Chapter 1):
```python
import os
from neo4j import GraphDatabase

QUERY = """
MATCH (me:Customer {customer_id: $id})-[:ORDERED_FROM]->(r:Restaurant)
      <-[:ORDERED_FROM]-(other:Customer)
WHERE other <> me
RETURN DISTINCT other.name AS name, r.name AS via
"""

with GraphDatabase.driver("neo4j://localhost:7687",
                          auth=("neo4j", os.environ["NEO4J_PASSWORD"])) as driver:
    records, summary, keys = driver.execute_query(QUERY, id=1)   # $id <- id=1
    for rec in records:
        print(rec["name"], "via", rec["via"])
```

Qdrant: the 3 dishes at most ₹100 closest to a search vector (exercise N6 in Chapter 1). The vector comes from an embedding model; here it is a small hand-made one:
```python
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6333")
hits = client.query_points(
    collection_name="dishes",
    query=[0.1, 0.95, 0.05],                      # the search vector
    query_filter=models.Filter(must=[
        models.FieldCondition(key="price", range=models.Range(lte=100)),
    ]),
    limit=3,
).points
for h in hits:
    print(h.payload["name"], round(h.score, 3))
```
With **pgvector** the same search is ordinary SQL through psycopg: `ORDER BY embedding <=> %s::vector LIMIT 3`, with the vector passed as a parameter. The pgvector Python package (`from pgvector.psycopg import register_vector`) lets you pass numpy arrays directly.

**In a pipeline**, loading vectors is the same batch idea as section 3: embed the rows in batches, then upsert them with a stable id (for example the dish id) so a rerun overwrites instead of duplicating, as in section 4.

---

## 6. SQLAlchemy & pandas

**SQLAlchemy** gives one interface over many databases, plus **connection pooling** (reusing connections instead of opening a new one per query):
```python
from sqlalchemy import create_engine, text

engine = create_engine("postgresql+psycopg://user:pwd@host:5432/practice", pool_pre_ping=True)
# other URLs: "mysql+pymysql://…", "mssql+pyodbc://…", "sqlite:///output/shop.db", "snowflake://…"

with engine.begin() as conn:                                  # a transaction
    rows = conn.execute(text("SELECT * FROM orders WHERE amount > :min"), {"min": 10000}).fetchall()
```
**pandas** reads and writes through SQLAlchemy:
```python
import pandas as pd
df = pd.read_sql("SELECT * FROM orders WHERE status = %(s)s", engine, params={"s": "DELIVERED"})
for chunk in pd.read_sql("SELECT * FROM big_table", engine, chunksize=50_000):   # chunked: memory-safe
    process(chunk)
df.to_sql("orders_copy", engine, if_exists="append", index=False, method="multi", chunksize=1000)
```
SQLAlchemy also has an ORM (Python classes mapped to tables). It's common in apps; data engineers mostly use Core + `text()` SQL.

---

## 7. Data engineering patterns

### Incremental extraction with a watermark
```python
def extract_changed(conn, last_watermark):
    sql = "SELECT * FROM orders WHERE updated_at > %s ORDER BY updated_at"
    with conn.cursor() as cur:
        cur.execute(sql, (last_watermark,))
        while rows := cur.fetchmany(10_000):
            yield rows                      # stream batches to the next step
```

### Staging-table load (safe swaps)
```
1. Load the new batch into  orders_stage   (TRUNCATE + bulk insert)
2. Validate it              (row counts, null checks, duplicates)
3. MERGE orders_stage → orders   (one transaction)
4. Record the run in a control table (rows, watermark, status)
```
That's the same pattern you'll implement with Delta Lake MERGE in the course.

### Spark + JDBC (course connection)
For big tables, let **Spark** read in parallel instead of Python loops (see Chapter 1, `database-commands/README.md`):
```python
df = (spark.read.format("jdbc").option("url", jdbc_url).option("dbtable", "orders")
      .option("partitionColumn", "order_id").option("lowerBound", 1).option("upperBound", 10_000_000)
      .option("numPartitions", 8).load())
```
Use plain Python drivers for small queries, control tables and metadata. Use Spark for bulk data.

---

## In PySpark
- `spark.sql("SELECT ...")` runs SQL on DataFrames and tables. There are no cursors; the result is a DataFrame.
- A **driver/control** pattern is common: Python reads a config or control table (e.g. a list of tables to ingest, with their watermarks), then loops over it, launching Spark reads.

## Common mistakes
1. Building SQL with f-strings or `+` from external values (SQL injection, quoting bugs)
2. Forgetting `commit()`, so the changes disappear
3. `fetchall()` on millions of rows
4. Opening a new connection per row or per query in loops (use one connection, or a pool)
5. Row-by-row inserts for big loads
6. Leaving connections open (use `with`)
7. Hard-coded credentials in connection strings

## Interview questions
1. What is SQL injection, and how do you prevent it?
2. Walk through how Python talks to a database (connect, cursor, execute, commit).
3. How do you load 10 million rows into PostgreSQL from Python efficiently?
4. What is connection pooling?
5. How do you make a database load idempotent?
6. `fetchall` vs `fetchmany` vs iterating over the cursor?
7. When would you use Spark JDBC instead of a Python driver?
8. How would you load embeddings into a vector database (Qdrant or pgvector) from Python so a rerun is safe?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#14-databases-from-python))
1. Create a SQLite file `output/shop.db`, load `products.csv` and the **valid** rows of `orders.csv` into tables, and query the revenue per status.
2. Write `upsert_orders(conn, rows)` that inserts or updates orders by `order_id`, and prove it's idempotent by running it twice.
3. Write `run_query(conn, sql, params=())` returning a list of dicts.
4. Demonstrate a rollback: insert 3 rows in a transaction where the 3rd violates the primary key, and show that 0 rows were saved.
5. Explain why `cur.execute(f"SELECT * FROM {table}")` might be acceptable while `f"... WHERE name = '{name}'"` is not, and how you'd make the first one safe.

**Next:** [15-pandas-essentials.md](15-pandas-essentials.md)
