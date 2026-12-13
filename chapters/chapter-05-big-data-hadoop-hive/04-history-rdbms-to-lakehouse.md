# 04: From RDBMS to Lakehouse: A Short History

> Each big data tool was built to fix a problem with the one before it. If you know the problem, you know why the tool exists. This lesson walks through the steps from about 1990 to today, each in a few lines.

## What you'll learn
- What each era fixed, and what new problem it created
- Where Hadoop, Hive, Spark, cloud warehouses and the lakehouse fit
- Why this course teaches Hadoop and Hive before Databricks

---

## 1. The timeline at a glance

```
1970s–90s       2003–04          2006         ~2008        ~2010s         2010s           ~2020
RDBMS &    ──► Google papers ──► Hadoop ──►   Hive    ──►  Spark   ──►  Cloud       ──► Lakehouse
warehouses     GFS, MapReduce    HDFS + MR    SQL on                    warehouses       (Delta, Iceberg,
(Oracle,                                      Hadoop                    + data lakes     Hudi)
Teradata)                                                               on S3
```

> **Dates:** the Google papers (GFS 2003, MapReduce 2004) and Hadoop's start (2006) are well documented. The other dates are approximate. ⚠️ VERIFY exact years before quoting them: Hive was built at Facebook around 2008; Spark started at UC Berkeley around 2009 and became an Apache top-level project around 2014; Hadoop 2 (with YARN) came around 2013 and Hadoop 3 around 2017; Delta Lake was open-sourced around 2019; the "lakehouse" paper is from around 2021.

---

## 2. Era 1: relational databases and data warehouses

**What it was:** Oracle, SQL Server, Teradata and similar products. Data lives in tables with a fixed schema. You ask questions in SQL. A *data warehouse* is a separate database built for reporting (Chapter 4).

**What it did well:** SQL, transactions, consistency, mature tools. Still the right choice for most applications today.

**The problem:** around 2000, web companies were producing data that didn't fit:
- **Too big:** scaling meant buying bigger, very expensive machines (lesson 2).
- **Too messy:** logs and web pages have no fixed schema, and the database wants one up front.
- **Too costly:** warehouse appliances and licences were priced per terabyte or per core.

---

## 3. Era 2: Google's papers (2003–2004)

Google had to store and index the whole web, and published two papers describing how it did so:

| Paper | Year | Idea | Became, in Hadoop |
|---|---|---|---|
| *The Google File System* (GFS) | 2003 | Store huge files across thousands of cheap machines, split into big chunks, each chunk copied 3 times | **HDFS** |
| *MapReduce: Simplified Data Processing on Large Clusters* | 2004 | Write two small functions (map and reduce); the framework runs them in parallel on the cluster and handles failures | **Hadoop MapReduce** |

**What it fixed:** cheap, reliable storage and processing at web scale, on commodity hardware.

Google did not release its code; it only published the ideas.

---

## 4. Era 3: Hadoop (2006)

Doug Cutting and Mike Cafarella were building an open-source web search engine called **Nutch**, and they hit the same scaling problem. They wrote open-source versions of GFS and MapReduce for it. In 2006 those parts became their own project, **Hadoop** (named after a toy elephant belonging to Cutting's son). Yahoo hired Cutting and ran Hadoop at very large scale, which made it popular.

**Hadoop = HDFS (storage) + MapReduce (processing)**, later + YARN (resource management).

**What it fixed:**
- Store petabytes on cheap machines (HDFS).
- Process them in parallel with automatic failure handling (MapReduce).
- Free and open source.
- **Schema-on-read:** dump raw files first, decide how to read them later.

**The new problems:**
- MapReduce jobs had to be written in **Java**, with lots of boilerplate. Analysts who knew SQL couldn't use it.
- Every job wrote its results to **disk**, so multi-step jobs were slow (lesson 8).
- Running a cluster was hard work.

---

## 5. Era 4: Hive, SQL on Hadoop (around 2008)

Facebook had analysts who knew SQL but not Java. It built **Hive**: you write SQL (called **HiveQL**), and Hive translates it into MapReduce jobs. Hive later became an Apache project.

**What it fixed:**
- Analysts could query Hadoop data with SQL.
- The **metastore**: a catalog that remembers which tables exist, their columns, and which HDFS folders hold their files. This idea outlived Hive itself (lesson 9).
- **Partitioned folders** like `order_date=2026-03-01/`, still the standard layout for data lakes (lesson 12).

**The new problem:** Hive on MapReduce was **slow**. Even a small query took tens of seconds or minutes, because it started MapReduce jobs that read and wrote disk. Fine for nightly reports, poor for exploring data. Later engines (Tez, LLAP) made it faster.

---

## 6. Era 5: Spark

**Spark** started at UC Berkeley's AMPLab. Its key idea: keep intermediate data **in memory** between steps instead of writing it to disk every time.

**What it fixed:**
- Much faster for multi-step jobs and for machine learning, which loops over the same data many times.
- A much nicer API: a few lines of Python, Scala or SQL instead of Java MapReduce classes.
- **One engine** for batch, SQL, streaming and machine learning.

Spark can still run **on** a Hadoop cluster: it reads from HDFS and gets machines from YARN. So Spark replaced MapReduce, not HDFS. The full comparison is in lesson 8. Chapters 8–12 teach Spark.

---

## 7. Era 6: cloud warehouses and data lakes on object storage

Running your own Hadoop cluster means buying machines, patching them and paying people to keep them running. Cloud platforms made that unnecessary:

| What changed | Old way (Hadoop) | Cloud way |
|---|---|---|
| Storage | HDFS on your own disks | **Object storage** (Amazon S3, Azure Data Lake Storage, Google Cloud Storage): cheap, practically unlimited, managed for you |
| Compute | Fixed cluster, always running | Start clusters when needed and stop them when done |
| Storage and compute | Same machines (data locality) | **Separated**: scale and pay for each independently |
| Warehouses | Hive on Hadoop | **Snowflake, BigQuery, Redshift, Synapse**: fully managed SQL warehouses (Ch 17) |

**The new problem:** companies now often had **two copies** of their data:
- a **data lake** (cheap files on S3) for raw data, data science and ML, and
- a **warehouse** (Snowflake etc.) for clean tables and BI reports.

Two systems means two copies, two bills and pipelines to keep them in sync. And files in a data lake have no transactions: if a job fails halfway, readers see half-written data, and you can't safely update or delete a row.

---

## 8. Era 7: the lakehouse

A **lakehouse** keeps data as open files (usually Parquet) in object storage, like a lake, but adds a **table format** on top that gives warehouse features:

| Feature | How |
|---|---|
| Transactions (ACID) | A transaction log records which files belong to each version of the table |
| `UPDATE`, `DELETE`, `MERGE` | Rewrite only the affected files and record the change in the log |
| Time travel | Read an older version of the table from the log |
| Schema enforcement and evolution | The log stores the schema; bad writes are rejected |

The three main table formats are **Delta Lake** (from Databricks), **Apache Iceberg** (from Netflix) and **Apache Hudi** (from Uber). You met the idea in [Chapter 4, lesson 3](../chapter-04-data-modeling/03-warehouse-lake-lakehouse.md); Chapter 7 teaches Delta Lake hands-on.

**What it fixed:** one copy of the data, in open formats, serving both BI and ML.

---

## 9. What each era kept from the last

| Idea | Started in | Still used in |
|---|---|---|
| Split files into big blocks, spread over machines | GFS/HDFS | Parquet row groups, Spark partitions, S3 multipart files |
| Move code to data, run many parallel tasks | MapReduce | Spark, every distributed SQL engine |
| Schema-on-read | Hadoop/Hive | Data lakes, Spark reading CSV/JSON |
| Table catalog (metastore) | Hive | Spark, Trino, AWS Glue Data Catalog, Databricks Unity Catalog |
| `column=value/` partition folders | Hive | Spark, Delta, Iceberg and Hudi on S3 |
| Columnar files (ORC, Parquet) | Hadoop ecosystem | Everywhere: Delta, Iceberg, Snowflake, BigQuery, DuckDB |
| SQL | 1970s | Every era. It never went away |

This is why the course teaches Hadoop and Hive first: **Databricks is these same ideas, managed for you and much faster.**

---

## Common mistakes
1. Saying "Spark replaced Hadoop". Spark replaced **MapReduce**. HDFS and YARN can still be used with it, though in the cloud object storage has mostly replaced HDFS.
2. Thinking Hive is a database. Hive is a SQL layer and catalog over files; the data lives in HDFS or object storage.
3. Thinking the lakehouse is a product. It is a design (open files + table format + catalog), built by several products.
4. Quoting exact years in an interview without being sure. The order of events, and why each happened, matter more.

## Interview questions
1. Why was Hadoop created? What problems did it solve that traditional databases could not?
2. What is Hive, and why did Facebook build it?
3. What is the difference between a data warehouse, a data lake and a lakehouse?
4. What does "separation of storage and compute" mean, and why does it matter?
5. Which ideas from Hadoop are still used in modern platforms?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#04-history-rdbms-to-lakehouse))
1. In one sentence each, say what problem these solved: HDFS, MapReduce, Hive, Spark, Snowflake, Delta Lake.
2. FoodRun keeps raw click logs on S3 and copies clean tables into a warehouse every night. Name two problems with this setup and how a lakehouse would help.
3. Name three ideas from Hive that you will see again in Databricks.

**Next:** [05-hdfs.md](05-hdfs.md)
