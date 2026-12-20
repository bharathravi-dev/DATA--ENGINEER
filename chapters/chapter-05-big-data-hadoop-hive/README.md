# Chapter 5: Big Data Evolution, Hadoop & Hive

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-5-big-data-evolution-hadoop--hive) (Phase 1, covered in the course 🎓).
> Previous: [Chapter 4: Data Modeling & Warehousing](../chapter-04-data-modeling/README.md) · Next: [Chapter 6: Databricks Platform](../chapter-06-databricks-platform/README.md)
>
> **Before you start:** Finish Ch 1 and Ch 4. The MapReduce code needs only Python 3, no Hadoop; the HiveQL part needs Docker.

## Why this chapter matters

- **Everything in Phase 1 builds on these ideas.** Spark, Databricks and Delta Lake (Chapters 6–9) all copy ideas from Hadoop: split big files into blocks, send the code to the data, run many small tasks in parallel, and keep a catalog of tables. Learn the ideas once here and the later tools make sense.
- **Interviewers still ask about it.** "How does HDFS store a file?", "Walk me through a MapReduce job", "Managed vs external table?", "Partitioning vs bucketing?" and "Why did Spark replace MapReduce?" are all common questions.
- **Hive's ideas live on.** Few new projects are built on Hadoop today, but Hive's **metastore** (a catalog of tables) and its **partitioned folder layout** (`order_date=2026-03-01/`) are used by Spark, Trino, Databricks and the cloud warehouses.
- **Some companies still run Hadoop clusters.** Many banks, telecoms and large enterprises still run them, and moving off Hadoop to the cloud is a common data engineering project.

## How this chapter is organised

### Part 1: Why "big data" needed new tools
| File | What you'll learn | Time |
|---|---|---|
| [01-what-is-big-data.md](01-what-is-big-data.md) | When data stops fitting on one computer; the **5 Vs**; FoodRun's growth story | 1 hr |
| [02-scaling-up-vs-out.md](02-scaling-up-vs-out.md) | Vertical vs horizontal scaling; commodity hardware; why "scale out" won | 1 hr |
| [03-distributed-computing-and-cap.md](03-distributed-computing-and-cap.md) ⭐ | Clusters, nodes, parallelism, failures, data locality, replication; the **CAP theorem** in plain words | 2 hrs |
| [04-history-rdbms-to-lakehouse.md](04-history-rdbms-to-lakehouse.md) | RDBMS → Google papers → Hadoop → Spark → cloud → lakehouse, and what each step fixed | 1 hr |

### Part 2: Hadoop ⭐
| File | What you'll learn | Time |
|---|---|---|
| [05-hdfs.md](05-hdfs.md) ⭐ | NameNode, DataNodes, **blocks**, **replication**, rack awareness, reads and writes, `hdfs dfs` commands | 3 hrs |
| [06-mapreduce.md](06-mapreduce.md) ⭐ | **Map, shuffle, reduce** step by step on FoodRun orders; combiners; running real Python mappers and reducers | 3 hrs |
| [07-yarn.md](07-yarn.md) | ResourceManager, NodeManager, ApplicationMaster, containers; schedulers | 1.5 hrs |
| [08-why-spark-replaced-mapreduce.md](08-why-spark-replaced-mapreduce.md) ⭐ | Disk vs memory, chained jobs, the developer experience; what Hadoop still does today | 1.5 hrs |

### Part 3: Hive ⭐
| File | What you'll learn | Time |
|---|---|---|
| [09-hive-architecture-and-metastore.md](09-hive-architecture-and-metastore.md) ⭐ | What Hive is; HiveServer2, Beeline, driver, **metastore**; schema-on-read; execution engines | 2 hrs |
| [10-hiveql-basics.md](10-hiveql-basics.md) | Databases, tables, loading data, queries; what differs from the SQL in Chapter 1 | 2 hrs |
| [11-managed-vs-external-tables.md](11-managed-vs-external-tables.md) ⭐ | Who owns the files; what `DROP TABLE` deletes; when to use each | 1.5 hrs |
| [12-partitioning-and-bucketing.md](12-partitioning-and-bucketing.md) ⭐ | Partitions (folders) vs buckets (files); static vs dynamic partitions; `MSCK REPAIR`; the small-files problem | 3 hrs |
| [13-hive-file-formats.md](13-hive-file-formats.md) ⭐ | Row vs columnar storage; TEXTFILE, SequenceFile, Avro, **ORC**, **Parquet**; compression | 2 hrs |

### Part 4: Build it & practise
| File | What it is |
|---|---|
| [14-mini-project-foodrun-orders.md](14-mini-project-foodrun-orders.md) ⭐ | **Mini project:** generate a week of FoodRun orders, run MapReduce jobs on them, then load them into Hive as partitioned, bucketed ORC tables and answer business questions ([project/README.md](project/README.md)) |
| [15-exercises.md](15-exercises.md) | 30 exercises: concepts, HDFS sums, MapReduce, HiveQL, design |
| [16-solutions.md](16-solutions.md) | Solutions to every exercise and "Try it yourself" question |
| [17-interview-questions.md](17-interview-questions.md) | 50 interview questions on big data, Hadoop and Hive, with answers |
| [18-practice-plan-and-checklist.md](18-practice-plan-and-checklist.md) | 2-week plan and the roadmap checklist |

## How to use this chapter
1. **Read Part 1 even if you are in a hurry.** Blocks, parallel tasks, replication and "move the code to the data" come back in every later chapter.
2. **Run the MapReduce code.** You need only Python 3, no Hadoop. The scripts in [project/](project/README.md) show every phase of a MapReduce job on your laptop.
3. **Run the HiveQL in Docker.** [project/run_hive_docker.sh](project/run_hive_docker.sh) starts the official Apache Hive 4 image, loads the FoodRun data and runs every query in [project/hive/](project/hive/): `00_hiveql_basics.hql` (lesson 10), `01_create_tables.hql`, `02_queries.hql` and the optional `03_acid_optional.hql`. The result tables shown under Hive queries in the lessons were first **computed from the same CSV files with Python**, then checked on a real `apache/hive:4.0.0` run (2026-12-13). They matched; the few places where Hive behaved differently from the first draft (for example, Hive 4 turning a plain `CREATE TABLE` into an external table with purge) are now explained in the lessons. The MapReduce results (lesson 6 and the mini project) are real output from the Python scripts.
4. **HDFS commands are read-along.** Running a real multi-machine HDFS cluster is heavy for a laptop, so lesson 5 shows each command with the output it gives on a cluster. You will use the same ideas in Databricks (DBFS and cloud storage) from Chapter 6 on.
5. Anything not yet checked against official docs is marked **⚠️ VERIFY**.

## Learning path
```
01 What is big data ─► 02 Scale up vs out ─► 03 DISTRIBUTED + CAP ⭐ ─► 04 History
                                                                           │
      ┌────────────────────────────────────────────────────────────────────┘
      ▼
05 HDFS ⭐ ─► 06 MAPREDUCE ⭐ ─► 07 YARN ─► 08 WHY SPARK WON ⭐
                                                │
      ┌─────────────────────────────────────────┘
      ▼
09 HIVE + METASTORE ⭐ ─► 10 HiveQL ─► 11 Managed vs external ─► 12 PARTITION & BUCKET ⭐ ─► 13 File formats
                                                                                              │
      ┌───────────────────────────────────────────────────────────────────────────────────────┘
      ▼
14 MINI PROJECT ⭐ ─► 15–18 Practice & interview
```

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1 SQL: everything you know about `SELECT`, `GROUP BY` and window functions works in HiveQL. The [Hive handbook page](../chapter-01-sql/database-commands/sql/hive/01-commands.md) is a command reference | Ch 6 Databricks, Ch 8–9 Spark: Spark replaces MapReduce, and Databricks' Unity Catalog takes the place of the Hive metastore |
| Ch 3 Linux: `cat`, `sort`, pipes. A MapReduce job is a big `cat \| map \| sort \| reduce` | Ch 7 Delta Lake: adds transactions on top of Parquet files laid out like Hive partitions |
| Ch 4 Modeling: partitioning, file formats and the lakehouse idea | Ch 11 Performance: partition pruning, small files and data skew come back in Spark |

## Key references
| Resource | Why |
|---|---|
| [Apache Hadoop docs](https://hadoop.apache.org/docs/stable/): *HDFS Architecture*, *MapReduce Tutorial*, *YARN* | The official design documents, short and readable |
| [Apache Hive docs](https://hive.apache.org/) and the Hive Language Manual | HiveQL syntax reference |
| *The Google File System* (2003) and *MapReduce: Simplified Data Processing on Large Clusters* (2004) | The two papers Hadoop is based on. The MapReduce paper is easy to read |
| *Hadoop: The Definitive Guide* (Tom White, 4th ed.) | The classic Hadoop book. Old, but the HDFS and MapReduce chapters still explain the ideas best |
| *Designing Data-Intensive Applications* (Kleppmann), Ch 5, 9 and 10 | Replication, consistency, CAP, and batch processing. The best book for the "why" |
