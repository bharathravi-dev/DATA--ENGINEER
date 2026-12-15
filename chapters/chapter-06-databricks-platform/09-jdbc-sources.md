# 09: JDBC sources

> Not every source drops files. FoodRun's **customers** live in an operational PostgreSQL database (the kind you used in Chapters 3 and 4). To bring them into the lakehouse you connect over **JDBC**: Spark sends SQL to the database and reads back the rows. This lesson shows the plain JDBC read, how to read in parallel without hurting the database, how to load only changed rows, and the newer no-code options.

## What you'll learn
- What JDBC is and the options a JDBC read needs
- Why you must never put a password in a notebook
- How to read a big table **in parallel** (`partitionColumn`, `numPartitions`)
- How to load **only changed rows** with a watermark column
- The alternatives: Lakehouse Federation and managed connectors

> This lesson is **read-along**: the chapter's project has no database source, so none of this was run. Code follows the Spark JDBC options, which are stable; Databricks-specific parts are marked ⚠️ VERIFY.

---

## 1. What JDBC is

**JDBC** (Java Database Connectivity) is a standard way for Java programs, and therefore Spark, to talk to a database. Each database ships a **driver**: PostgreSQL, MySQL, SQL Server, Oracle all have one. Databricks Runtime already includes drivers for the common databases (⚠️ VERIFY the list for your runtime version).

Think of it as a phone call: Spark dials the database (the **URL**), says who it is (**user and password**) and asks a question (**a table or a query**).

```python
customers = (
    spark.read.format("jdbc")
    .option("url", "jdbc:postgresql://db.foodrun.internal:5432/foodrun")   # where
    .option("dbtable", "public.customers")                                 # what
    .option("user", dbutils.secrets.get("foodrun", "pg_user"))             # who
    .option("password", dbutils.secrets.get("foodrun", "pg_password"))
    .load()
)
customers.write.mode("overwrite").saveAsTable("foodrun_dev.bronze.customers")
```

| Option | Meaning |
|---|---|
| `url` | `jdbc:<database>://<host>:<port>/<database name>` |
| `dbtable` | A table, or a sub-query in brackets with an alias: `(SELECT ...) AS t` |
| `query` | A plain SQL query (use `dbtable` **or** `query`, not both) |
| `user`, `password` | From a **secret**, never typed in |
| `fetchsize` | Rows fetched per round trip (bigger = fewer trips; driver default is often small) |

### Never put the password in the notebook

```python
.option("password", "Foodrun@123")      # ❌ it's now in Git history, in run output, everywhere
.option("password", dbutils.secrets.get("foodrun", "pg_password"))   # ✅
```

Secrets are covered in lesson 13. If you print a secret, Databricks shows `[REDACTED]` instead.

---

## 2. Reading in parallel without hurting the database

A plain JDBC read uses **one connection**, so one task pulls the whole table. For 50 million rows that is slow.

Tell Spark how to split the table:

```python
orders = (
    spark.read.format("jdbc")
    .option("url", url).option("user", user).option("password", pwd)
    .option("dbtable", "public.orders")
    .option("partitionColumn", "order_id")    # a numeric, date or timestamp column
    .option("lowerBound", "1")
    .option("upperBound", "50000000")
    .option("numPartitions", "8")             # 8 connections, 8 tasks
    .load()
)
```

Spark makes 8 queries, each with a `WHERE` range on `order_id`:

```
task 1: WHERE order_id <  6250001  (or NULL)
task 2: WHERE order_id >= 6250001 AND order_id < 12500001
...
task 8: WHERE order_id >= 43750001
```

Things beginners get wrong:

| Mistake | What happens |
|---|---|
| Thinking the bounds **filter** rows | They don't. They only decide the split; rows outside go to the first or last task |
| Choosing a skewed column | One task gets most rows; no speed-up |
| `numPartitions = 200` | 200 connections open at once on a production database; the DBA will call you |
| Reading the live primary in business hours | Slows the app; read from a **read replica** if there is one |

Start with 4 to 8 partitions and agree on the number with whoever owns the database.

---

## 3. Load only what changed

Copying the whole `customers` table every night works when it is small. When it grows, load only changed rows, using a column such as `updated_at`:

```
night 1: SELECT * FROM customers                                        → 1,000,000 rows
night 2: SELECT * FROM customers WHERE updated_at >  '2026-03-01 06:00' →     3,214 rows
night 3: SELECT * FROM customers WHERE updated_at >  '2026-03-02 06:00' →     2,987 rows
```

```python
last = spark.sql("SELECT coalesce(max(updated_at), '1970-01-01') FROM foodrun_dev.bronze.customers").first()[0]

changed = (
    spark.read.format("jdbc")
    .option("url", url).option("user", user).option("password", pwd)
    .option("query", f"SELECT * FROM public.customers WHERE updated_at > '{last}'")
    .load()
)
```

Then **merge** the changed rows into the table (insert new customers, update existing ones). `MERGE INTO` is a Delta feature covered in Chapter 7.

Limits of this approach:
- **Deleted rows are invisible.** A deleted customer has no `updated_at` to find.
- It trusts the app to always set `updated_at`.

Both are solved by **CDC** (change data capture), which reads the database's change log instead. That is Chapter 14.

---

## 4. Alternatives to hand-written JDBC

| Option | What it is | When |
|---|---|---|
| **Plain JDBC** (this lesson) | Your own code, full control | Any database with a driver |
| **Lakehouse Federation** | Register the database once as a **foreign catalog** in Unity Catalog, then query its tables with SQL without copying them | Exploring, small lookups, occasional joins |
| **Lakeflow Connect** managed connectors | Databricks-built ingestion from some databases and SaaS apps (Salesforce, etc.), often with CDC built in | When a connector exists for your source (⚠️ VERIFY the current list) |

Lakehouse Federation, roughly (⚠️ VERIFY exact syntax and options):

```sql
CREATE CONNECTION foodrun_pg TYPE postgresql
OPTIONS (host 'db.foodrun.internal', port '5432',
         user secret('foodrun', 'pg_user'), password secret('foodrun', 'pg_password'));

CREATE FOREIGN CATALOG foodrun_pg_cat USING CONNECTION foodrun_pg
OPTIONS (database 'foodrun');

SELECT count(*) FROM foodrun_pg_cat.public.customers;   -- runs against Postgres live
```

Federation **queries** the source each time; it does not build history. For a bronze table that keeps history, you still copy the data in.

### Try it
1. Open the PostgreSQL database from Chapter 3 (Docker). Which column in your tables could be a `partitionColumn`? Is it evenly spread?
2. Write the `query` for an incremental load of a table with an `updated_at` column. What happens to a row deleted yesterday?
3. Explain in two sentences why `numPartitions = 100` is a bad default.

---

## Summary

- JDBC read = `url` + `dbtable` or `query` + user and password **from secrets**.
- One connection by default; use `partitionColumn`, `lowerBound`, `upperBound`, `numPartitions` to read in parallel. The bounds do **not** filter.
- Be kind to the source: few connections, a read replica, off-peak hours.
- Incremental loads use a watermark column (`updated_at`) and miss deletes; CDC (Chapter 14) fixes that.
- Lakehouse Federation queries a database in place; managed connectors ingest without code.

**Next:** [10: Unity Catalog: the namespace and volumes](10-unity-catalog-namespace-and-volumes.md)
