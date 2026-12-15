# 09: Hive architecture and the Metastore ⭐

> In 2008, Facebook had analysts who knew SQL and a Hadoop cluster that only understood Java MapReduce. Writing a Java job for every question was too slow. So they built **Hive**: you write SQL, and Hive turns it into distributed jobs over files in HDFS. Hive's most lasting idea, the **Metastore** (a catalog of tables), still powers Spark, Databricks and many lakehouse tools today.

## What you'll learn
- What Hive is, and what it is **not** (it is not a database)
- **Schema-on-read** vs schema-on-write
- The parts of Hive: clients, **HiveServer2**, the **Driver**, the **Metastore**, the execution engine
- What happens when you run one query, step by step
- How to start Hive 4 in Docker and connect with **Beeline**

---

## 1. Hive in one picture

```
   You write:   SELECT city, COUNT(*) FROM orders GROUP BY city;
                               │
                               ▼
                       ┌───────────────┐       "where are the files for 'orders',
                       │     HIVE      │◄────── and what columns do they have?"
                       │ (SQL → jobs)  │       ┌───────────────┐
                       └───────┬───────┘       │   METASTORE   │
                               │               └───────────────┘
                               ▼
                    MapReduce / Tez / Spark jobs on YARN
                               │
                               ▼
               files in HDFS (or S3): /warehouse/foodrun.db/orders/...
```

**Hive is a SQL layer over files.** The data stays as ordinary files (CSV, ORC, Parquet) in HDFS or cloud storage. Hive adds two things:
1. a **catalog** that says "the table `orders` lives in this folder, and has these columns", and
2. a **compiler** that turns SQL into distributed jobs.

### Hive is not a database for apps

| | PostgreSQL / MySQL | Hive |
|---|---|---|
| Built for | Many small reads/writes (OLTP) | Big scans and aggregations (OLAP, batch) |
| A simple query takes | Milliseconds | Seconds to minutes (it starts distributed jobs) |
| Indexes, row updates | Yes, central | Limited: updates only on ACID tables (lesson 10) |
| Where the data lives | Inside the database's own files | Plain files in HDFS/S3 that other tools can read too |

Never use Hive as the database behind a FoodRun app screen. Use it for "total revenue per city last month over 2 billion orders".

---

## 2. Schema-on-read vs schema-on-write

This is the most important idea in this lesson.

**Schema-on-write** (PostgreSQL): the table has a strict schema. Every row is checked **when it is written**. A bad row is rejected.

**Schema-on-read** (Hive): the files are just files. Hive applies the table's schema **when it reads them**. Nothing is checked on write.

Example. The table says `total_amount INT`, and one line in the CSV is:

```
113,2026-03-08,20:10:00,Mumbai,4,Slice Street,Pizza,4471,DELIVERED,UPI,abc
```

- PostgreSQL `COPY`: **fails** with an error. Nothing is loaded.
- Hive: the file is accepted without complaint. When you query it, `total_amount` is **NULL** for that row, because `abc` can't be read as an INT.

| | Schema-on-write | Schema-on-read |
|---|---|---|
| Checks data | On load | On query |
| Loading | Slower, strict | Fast: just copy files into the folder |
| Bad data | Rejected early | Silently becomes NULL |
| Change schema | Migrate the data | Change the table definition; the files are untouched |
| Many tools reading the same files | Hard | Easy |

**Lesson for later:** schema-on-read is flexible but dangerous. Bad data hides as NULLs. That is why data quality checks (Chapter 20) and table formats with enforced schemas (Delta, Iceberg, Chapter 7) became important.

---

## 3. The parts of Hive

```
 ┌───────────────────────────────────────────────────────────────┐
 │ CLIENTS: Beeline · JDBC/ODBC (BI tools, Python) · Hue · ...    │
 └──────────────────────────────┬────────────────────────────────┘
                                │ port 10000
 ┌──────────────────────────────▼────────────────────────────────┐
 │ HIVESERVER2                                                    │
 │   ┌─────────────────── DRIVER ──────────────────────┐          │
 │   │ Compiler ──► Optimizer ──► Executor               │◄────────┼──► METASTORE service
 │   └─────────────────────────────────────────────────┘          │        │
 └──────────────────────────────┬────────────────────────────────┘        ▼
                                │                               Metastore database
                                ▼                               (Derby / MySQL / PostgreSQL)
               EXECUTION ENGINE: Tez / MapReduce / Spark on YARN
                                │
                                ▼
                          HDFS / S3 files
```

| Part | What it does |
|---|---|
| **Clients** | **Beeline** (the command-line client), JDBC/ODBC drivers for BI tools and Python, web UIs such as Hue |
| **HiveServer2 (HS2)** | The server clients connect to, on port **10000**. Handles many users, logins and sessions. Its web UI is on port **10002** |
| **Driver** | Takes one query through its life: **compiler** (parse SQL, check tables and columns against the Metastore, build a plan), **optimizer** (improve the plan), **executor** (run the plan's jobs in order) |
| **Metastore** | The catalog: databases, tables, columns, types, file format, folder location, partitions. Stored in a normal relational database |
| **Execution engine** | Runs the plan on the cluster: **MapReduce** (original), **Tez** (the default in Hive 4), or **Spark** |

The old `hive` command-line tool talked to the Driver directly, with no server. It is deprecated; use **Beeline** with HiveServer2.

---

## 4. The Metastore: Hive's lasting idea

The Metastore holds **metadata** (data about data), never the rows themselves.

For the FoodRun table `orders`, it stores something like:

| Stored | Example |
|---|---|
| Database | `foodrun` |
| Table, type | `orders`, managed table (lesson 11) |
| Columns | `order_id INT, order_time STRING, city STRING, ...` |
| Location | `/user/hive/warehouse/foodrun.db/orders` |
| Format | ORC (lesson 13) |
| Partitions | `order_date=2026-03-01`, `order_date=2026-03-02`, ... each with its own folder (lesson 12) |
| Statistics | number of rows, number of files, size (used by the optimizer) |

### Three ways to run the Metastore

| Mode | How | Use |
|---|---|---|
| **Embedded** | Metastore code and an embedded **Derby** database inside the Hive process. Derby is the default | Learning only. Only one connection at a time |
| **Local** | Metastore code inside HiveServer2, with an external MySQL/PostgreSQL database | Small setups |
| **Remote** | A separate **Metastore service** (default port 9083 ⚠️ VERIFY) in front of MySQL/PostgreSQL. HiveServer2, Spark, Presto/Trino, Impala all connect to it | **Production** |

### Why the Metastore outlived Hive's engine

Because the catalog is separate from the engine, **many engines can share one set of tables**:

```
          Hive ──┐
     Spark SQL ──┤
 Presto/Trino ──┼──► Hive Metastore ──► "orders is ORC at s3://.../orders/"
        Impala ──┤
 AWS Glue jobs ──┘
```

- **AWS Glue Data Catalog** is a managed catalog that speaks the Hive Metastore API ⚠️ VERIFY wording.
- **Databricks** used a Hive Metastore per workspace before **Unity Catalog** (Chapter 6).
- **Iceberg and Delta** tables (Chapter 7) are often registered in a Hive Metastore or its successors.

When people say "the catalog" in a modern data platform, they mean the idea Hive's Metastore started.

---

## 5. One query, step by step

```sql
SELECT city, COUNT(*) AS orders
FROM foodrun.orders
WHERE order_date = '2026-03-03'
GROUP BY city;
```

1. **Beeline** sends the SQL to **HiveServer2** on port 10000.
2. The **compiler** parses it and asks the **Metastore**: does `foodrun.orders` exist? Does it have `city` and `order_date`? Where are its files? What are its partitions?
3. It builds a logical plan: scan → filter → group → count.
4. The **optimizer** improves it. Here: `order_date` is a partition column, so it reads **only** the folder `order_date=2026-03-03` (**partition pruning**, lesson 12) and only the `city` column if the format allows (ORC, lesson 13).
5. The plan becomes a DAG of **Tez** tasks (or MapReduce jobs). In MapReduce terms: map = read and emit `(city, 1)`; shuffle by city; reduce = count.
6. The **executor** submits the work to **YARN** (lesson 7) and waits.
7. Results go back through HiveServer2 to Beeline.

You can see the plan without running it:

```sql
EXPLAIN SELECT city, COUNT(*) FROM foodrun.orders GROUP BY city;
```
The output lists stages, operators (`TableScan`, `Filter Operator`, `Group By Operator`, `Reduce Output Operator`), and for Tez, the vertices (`Map 1`, `Reducer 2`). The exact output depends on version and engine.

---

## 6. Run Hive 4 yourself (Docker)

The official Apache Hive image starts HiveServer2 with an embedded Metastore, which is enough for learning.

> **Tested.** These commands follow the Apache Hive Docker quickstart and were run on apache/hive:4.0.0 (2026-12-13). In that image, HiveServer2 runs with an embedded Metastore, the engine is Tez (`hive.execution.engine=tez`) and the warehouse is `file:/opt/hive/data/warehouse` on the container's own disk. Your timings and log lines will differ a little.

```bash
# 1. Start HiveServer2 (downloads the image the first time)
docker run -d -p 10000:10000 -p 10002:10002 \
  --env SERVICE_NAME=hiveserver2 --name hive4 apache/hive:4.0.0

# 2. Wait about 30–60 seconds, then connect with Beeline inside the container
docker exec -it hive4 beeline -u 'jdbc:hive2://localhost:10000/'
```
```sql
-- 3. Inside Beeline
SHOW DATABASES;          -- you should see: default
CREATE DATABASE foodrun;
USE foodrun;
SHOW TABLES;             -- empty for now
!quit
```
```bash
# 4. Stop and remove when done
docker rm -f hive4
```

- Open `http://localhost:10002` to see the HiveServer2 web UI: open sessions and recent queries.
- With the embedded Metastore, **tables vanish when you remove the container**. That's fine for practice.
- The [mini project](14-mini-project-foodrun-orders.md) has a script, `project/run_hive_docker.sh`, that does all of this and loads FoodRun data.

---

## 7. Hive today

| Then (2010s) | Now |
|---|---|
| Hive on MapReduce: minutes per query | Hive on Tez, with LLAP caching ⚠️ VERIFY: much faster, still on-prem |
| The main SQL tool on Hadoop | Mostly replaced by Spark SQL, Trino/Presto, and cloud warehouses for new work |
| Hive Metastore | **Still everywhere**: the catalog behind Spark, Trino, Glue; replaced in Databricks by Unity Catalog |
| Hive tables (folder = table) | Evolved into Iceberg / Delta tables that add transactions and time travel |

You will still meet Hive in older companies, in the Metastore, in partition folders like `order_date=2026-03-01`, and in HiveQL syntax that Spark SQL kept.

---

## Common mistakes
1. **Calling Hive a database.** It is a SQL engine plus a catalog over files.
2. **Expecting errors for bad data.** Schema-on-read turns unreadable values into NULL, silently.
3. **Thinking the Metastore holds the data.** It holds only metadata. The rows are in files.
4. **Using the embedded Derby Metastore beyond practice.** It allows one connection and is lost with the container.
5. **Using the old `hive` CLI.** Connect with Beeline to HiveServer2.

## Interview questions
1. What is Hive, and how is it different from a relational database?
2. Explain schema-on-read vs schema-on-write, with a trade-off for each.
3. What does the Hive Metastore store? What are its three deployment modes?
4. Walk through what happens when you run a SELECT in Hive.
5. Why is the Hive Metastore still important when few people use Hive's engine?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#09-hive-architecture-and-metastore))
1. A table has `total_amount INT`. Its CSV file contains the values `250`, `  300`, `abc`, and an empty field. Which ones would you expect to come back as NULL? (Mark your answer to check later in Docker.)
2. Your team runs Hive, Spark and Trino on the same S3 data. Which Metastore mode do you need, and why?
3. Put these in order for one query: Metastore lookup, YARN runs tasks, Beeline sends SQL, optimizer prunes partitions, results returned, compiler parses SQL.

**Next:** [10-hiveql-basics.md](10-hiveql-basics.md)
