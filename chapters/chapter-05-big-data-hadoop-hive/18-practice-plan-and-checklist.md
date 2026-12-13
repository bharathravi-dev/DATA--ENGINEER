# 18: 2-Week Practice Plan & Completion Checklist

This file turns Chapter 5 into a plan you can follow day by day, and gives you a checklist so you know when you're done.

You don't need to finish this chapter perfectly before you start the course's Databricks classes. Aim for "I can explain it and I've run it once." Spark will make the ideas stick.

---

## Daily routine (about 1–1.5 hours alongside the course)

| Time | Activity |
|---|---|
| 40 min | Read one topic file. Type the commands and queries yourself; don't copy and paste |
| 20 min | Do that file's "Try it yourself" section |
| 15 min | Do 2–3 exercises from [15](15-exercises.md), **or** answer 3 questions from [17](17-interview-questions.md) out loud |
| Always | For every tool, ask three questions: **Where is the data stored? How is it split up? What moves over the network?** |

> 💡 Those three questions are the whole chapter in one line. HDFS answers the first two. MapReduce, Spark and Hive are all ways to answer the third one cheaply.

---

## 2-week plan

| Week | Files | Practice | Milestone |
|---|---|---|---|
| **Week 1: How big data works** | **01**, 02, **03**, 04, **05**, **06**, 07, 08 | Exercises A1–A8 and B1–B8. Run [`project/run_local.sh`](project/run_local.sh). Run the MapReduce simulator with and without `--combiner` | You can draw HDFS (NameNode, DataNodes, blocks, replicas) and walk one word-count job through split → map → shuffle → reduce without notes |
| **Week 2: Hive and the project** | **09**, **10**, 11, **12**, 13, **14**, **17** | Exercises C1–C10 and D1–D6. Run the Hive part of the mini project in Docker (the Docker script was tested end to end on apache/hive:4.0.0, 2026-12-13). Answer 10 interview questions a day out loud | You can create an external partitioned table, prove that partition pruning worked, and explain managed vs external in one sentence |

**Bold** files are the ones to read most carefully. If you're short on time, do the bold ones first.

**If the Docker step fails on your laptop,** don't get stuck. Read the HiveQL in [`project/hive/`](project/hive/), compare it with the Python results in [14](14-mini-project-foodrun-orders.md), and move on. You'll run the same kind of SQL on Databricks in Chapter 6.

### How the course phases connect

| Course phase | Use this chapter for |
|---|---|
| Phase 1: Databricks, Hive | Hive tables, the metastore, partitions, managed vs external tables and file formats. Databricks uses the same ideas with new names: the Hive metastore → Unity Catalog, and ORC/Parquet → Delta |
| Phase 2: PySpark | MapReduce → Spark (lesson 08): partitions, the shuffle, combiners (Spark plans this for you underneath `groupBy`), and data skew |
| Phase 3: Kafka, Cassandra, Airflow | Replication, failure handling and the CAP trade-off (lesson 03). Kafka and Cassandra are distributed systems too, so the same three questions apply |

---

## Practice resources

| Resource | Good for |
|---|---|
| Apache Hadoop documentation (hadoop.apache.org) | HDFS commands and the HDFS and YARN architecture pages |
| Apache Hive Language Manual (on the Hive wiki) | Exact HiveQL syntax: DDL, `INSERT`, partitions and functions |
| The Google File System paper (2003) | Where HDFS came from. Read the introduction and the architecture section |
| The MapReduce paper by Dean and Ghemawat (2004) | Where MapReduce came from. Short and readable |
| *Hadoop: The Definitive Guide* by Tom White | The full reference, if you want more depth on HDFS, YARN and MapReduce |
| *Designing Data-Intensive Applications* by Martin Kleppmann | Replication, partitioning and batch processing explained without a specific tool. The best "architect" book for this chapter |
| The `apache/hive` image on Docker Hub | Running Hive on your laptop (used by the mini project) |
| Databricks Academy | The bridge to Chapter 6: the same table ideas on a modern platform |

### Design challenges (try them with no hints, 20 minutes each)

1. FoodRun stores 2 years of orders, about 5 million a day. Design the Hive table: managed or external, which partition column, which file format, and roughly how many partitions you'll end up with.
2. A query that filters on one day still reads the whole table. List three reasons this can happen and how you'd check each one.
3. A daily job that counts orders per restaurant has one reducer running for 2 hours while the others finish in 5 minutes. Explain what's going on and give two fixes.
4. Your manager asks, "Why don't we just use one big PostgreSQL server for 50 TB of order history?" Write a five-line answer that's fair to both sides.
5. A DataNode holding 3 TB dies at 2 a.m. Walk through what HDFS does on its own, what (if anything) the on-call engineer must do, and whether any data is lost.

---

## Chapter 5 completion checklist

Tick an item only when you can do it **without looking at the notes**.

### Foundations (lessons 01–04)
- [ ] I can explain what makes data "big" using volume, velocity and variety, with a FoodRun example of each
- [ ] I can explain scale up vs scale out, and why big data systems scale out
- [ ] I can explain why moving the code to the data beats moving the data to the code
- [ ] I can explain what a distributed system must handle (machines failing, slow networks) and what fault tolerance means
- [ ] I can explain the CAP theorem with one FoodRun example, and say which side HDFS picks
- [ ] I can tell the short history: RDBMS → data warehouse → Hadoop → Spark → lakehouse

### HDFS (lesson 05)
- [ ] I can draw the NameNode, DataNodes, blocks and replicas, and say what each one stores
- [ ] I can work out how many blocks and replicas a file needs, for a given block size and replication factor
- [ ] I can explain what happens when a DataNode dies, and why the NameNode used to be a single point of failure
- [ ] I can explain the "small files problem" and two ways to fix it
- [ ] I know the basic `hdfs dfs` commands: `-ls`, `-put`, `-get`, `-cat`, `-mkdir` and `-du`

### MapReduce & YARN (lessons 06–07)
- [ ] I can walk one job through input split → map → combine → shuffle and sort → reduce
- [ ] I wrote a mapper and a reducer in Python and ran them with `cat | mapper | sort | reducer`
- [ ] I ran the simulator with and without `--combiner` and can explain why the shuffle dropped from 92,986 pairs to 28
- [ ] I can explain what YARN does: the ResourceManager, NodeManagers and containers
- [ ] I can explain data skew and one way to fix it

### The move to Spark (lesson 08)
- [ ] I can explain why MapReduce is slow for jobs with many steps (it writes to disk between every step)
- [ ] I can say what Spark kept from MapReduce (splits, map, shuffle, reduce) and what it changed (memory, one plan for many steps)
- [ ] I can explain where MapReduce and Hadoop still show up today, such as old clusters that nobody has migrated

### Hive (lessons 09–11)
- [ ] I can explain what Hive is: SQL on top of files, with a metastore that remembers the table definitions
- [ ] I can explain schema-on-read vs schema-on-write
- [ ] I can create a managed table and an external table, and say what `DROP TABLE` does to each
- [ ] I can load data with `LOAD DATA` and with `INSERT ... SELECT`
- [ ] I can write a `GROUP BY` query and a window function query in HiveQL

### Partitioning, bucketing & formats (lessons 12–13)
- [ ] I can create a partitioned table and explain the folder layout it makes (`order_date=2026-03-01/`)
- [ ] I can prove partition pruning worked by using `EXPLAIN` or by checking how much data was read
- [ ] I can explain static vs dynamic partition inserts
- [ ] I can explain bucketing and when it helps (joins and sampling)
- [ ] I can compare CSV, ORC and Parquet: row vs column storage, compression, and which to choose
- [ ] I can explain why too many partitions is as bad as too few

### Project (lesson 14)
- [ ] I generated 100,000 FoodRun orders with `generate_orders.py`
- [ ] I got the expected orders per city: Bangalore 40,013, Chennai 11,959, Hyderabad 19,982, Mumbai 28,046
- [ ] I got delivered revenue of 59,326,450 from 92,986 delivered orders
- [ ] I ran the HiveQL in Docker, or read it and checked it against the Python results
- [ ] I measured the CSV, ORC and Parquet sizes, or wrote down why I couldn't

### Interview readiness
- [ ] I can answer all 50 questions in [17](17-interview-questions.md) out loud, without notes, in under 2 minutes each
- [ ] I can do the rapid-fire round in under 10 minutes
- [ ] I finished exercises A–D in [15](15-exercises.md) before reading [16](16-solutions.md)

---

## Portfolio checklist

- [ ] Put the mini project in its own GitHub repo, or a folder in your notes repo, with a README that has a diagram, how to run it and the results table
- [ ] Write a short note: "MapReduce vs Spark: what changed and why", in your own words
- [ ] Add one screenshot or pasted output showing partition pruning working (an `EXPLAIN` plan, or the bytes read)
- [ ] Add a "what I'd do differently on Databricks" section to the project README. Come back and fill it in after Chapter 6

---

**Previous chapter:** [Chapter 4: Data Modeling](../chapter-04-data-modeling/README.md)
**Next chapter:** [Chapter 6: Databricks Platform](../../DATA_ENGINEERING_ROADMAP.md#chapter-6-databricks-platform) (detailed notes coming before the matching course class)
