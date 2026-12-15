# 08: Why Spark replaced MapReduce ⭐

> MapReduce proved that cheap machines could process huge data. But by about 2014, most new big-data work was moving to **Apache Spark**. This lesson explains why, using what you already know from lesson 6. Here you learn only *why* Spark won. *How* to use it is Chapters 8–9.

## What you'll learn
- The three things that made MapReduce slow for many jobs
- Spark's four big ideas: **in memory**, **DAG**, **lazy evaluation**, and **one engine for many jobs**
- The same FoodRun job written in MapReduce and in Spark, side by side
- What Spark kept from Hadoop, and where MapReduce still shows up

---

## 1. Where MapReduce hurts

In lesson 6 you saw that every MapReduce job does map → shuffle → reduce, then **writes the result to HDFS**. That is fine for one step. Real pipelines have many steps.

**Example: a FoodRun report.** "For each city, find the top restaurant by delivered revenue, then join the restaurant's rating."

In MapReduce this needs a chain of jobs:

```
Job 1: filter DELIVERED, sum revenue per (city, restaurant) ──► write to HDFS (3 copies)
Job 2: read job 1 output, pick top restaurant per city       ──► write to HDFS (3 copies)
Job 3: read job 2 output + ratings, join                     ──► write to HDFS (3 copies)
```

Three problems:

| Problem | What happens |
|---|---|
| **Disk between every step** | Each job writes its full output to HDFS (replicated 3 times, lesson 5), and the next job reads it all back. Most of the time goes on disk and network, not on computing |
| **Start-up cost** | Each job starts new containers on YARN (lesson 7). Even a tiny job takes seconds to many seconds before doing any work |
| **Only map and reduce** | Joins, sorts, and loops must be squeezed into map/reduce shapes, often by hand |

It is worst for **iterative** work: machine learning and graph algorithms run the same step 10, 50, or 100 times over the same data. MapReduce reads the data from disk every time.

---

## 2. Spark's four big ideas

Spark started as a research project at UC Berkeley's AMPLab (2009) and became a top-level Apache project in 2014.

### Idea 1: keep data in memory between steps
Spark passes intermediate results between steps **in memory** where it can, and you can ask it to **cache** a dataset you will reuse.

```
MapReduce:  step 1 → [HDFS] → step 2 → [HDFS] → step 3 → [HDFS]
Spark:      step 1 → (memory) → step 2 → (memory) → step 3 → [output]
```
Spark still uses disk when it must: when data does not fit in memory, and for the shuffle files between stages. "In memory" means "avoids disk when it can", not "never touches disk".

### Idea 2: a DAG of steps, not one map + one reduce
You write the whole pipeline. Spark turns it into a **DAG** (directed acyclic graph: a flow chart of steps with no loops back) and splits it into **stages** at each shuffle.

```
read CSV ─► filter DELIVERED ─► map to (city, restaurant, amount) ─┐
                                                                   │ shuffle
            ┌──────────────────────────────────────────────────────┘
            ▼
        sum per (city, restaurant) ─► rank per city ─► join ratings ─► write
```
Steps that don't need a shuffle (read, filter, map) run together in one pass, with no disk in between. One Spark job can replace a chain of MapReduce jobs.

### Idea 3: lazy evaluation
When you write `filter(...)` in Spark, nothing runs yet. Spark only records the step. Work starts when you ask for a result (`count()`, `show()`, `write`). Because Spark sees the whole plan first, it can optimize it, for example by reading only the columns you use.

### Idea 4: one engine, many kinds of work
On Hadoop, each kind of work needed its own tool. Spark covers most of them with one engine and one API:

| Work | Hadoop-era tool | Spark |
|---|---|---|
| Batch processing | MapReduce | Spark core / DataFrames |
| SQL | Hive | **Spark SQL** |
| Machine learning | Mahout | **MLlib** |
| Streaming | Storm (separate project) | **Structured Streaming** |
| Graphs | Giraph | GraphX |

And Spark works with Python, Scala, Java, SQL and R. MapReduce was mainly Java (or Streaming, lesson 6).

---

## 3. The same job, side by side

**Delivered revenue per city**, the job from lesson 6.

**MapReduce (Streaming)** needs two scripts plus a long command:

```python
# mapper_city_revenue.py
for line in sys.stdin:
    f = line.strip().split(",")
    if f[0] == "order_id" or f[8] != "DELIVERED":
        continue
    print(f"{f[3]}\t{f[10]}")
```
```python
# reducer_sum.py: about 15 lines that read sorted pairs and sum each key
```
```bash
hadoop jar hadoop-streaming.jar -input ... -output ... -mapper ... -reducer ... -combiner ... -file ... -file ...
```

**Spark (PySpark)**: read-along. You will run code like this in Chapters 8–9.

```python
orders = spark.read.csv("orders_sample.csv", header=True, inferSchema=True)

(orders
   .filter(orders.status == "DELIVERED")
   .groupBy("city")
   .sum("total_amount")
   .show())
```

**Spark SQL**:
```sql
SELECT city, SUM(total_amount)
FROM orders
WHERE status = 'DELIVERED'
GROUP BY city;
```

All three give the same answer on the sample (lesson 6): Bangalore 1377, Chennai 520, Hyderabad 796, Mumbai 2392. Spark plans the map, combine, shuffle and reduce for you. You saw those phases by hand in lesson 6, so now you know what `groupBy` really does underneath.

---

## 4. How much faster?

You will often read "Spark is up to 100× faster than MapReduce in memory, 10× on disk". That comes from early Spark marketing and benchmarks ⚠️ VERIFY. Real speed-ups depend on the job:

| Job type | Typical gain |
|---|---|
| Iterative (ML, graphs) over cached data | Very large: MapReduce rereads disk each loop, Spark doesn't |
| Multi-step pipelines | Large: no HDFS write between steps, no job start-up per step |
| One simple pass over huge data (scan once, write once) | Smaller: both are limited by reading the disk |

A famous data point: in the 2014 Daytona GraySort benchmark, Spark sorted 100 TB in about 23 minutes on 206 machines. The previous record, set with Hadoop MapReduce, was about 72 minutes on 2,100 machines ⚠️ VERIFY. That is roughly 3× faster with about one-tenth of the machines, on a job that is mostly disk and network.

In an interview, don't just say "100× faster". Say **why**: no disk between steps, one DAG instead of a job chain, caching for repeated work, and planning the whole query before it runs.

---

## 5. What Spark kept from Hadoop

Spark replaced MapReduce **as the compute engine**. It did not replace the rest of Hadoop at first:

| Hadoop part | With Spark |
|---|---|
| **HDFS** (lesson 5) | Spark reads and writes HDFS directly. Later, mostly S3 / ADLS / GCS |
| **YARN** (lesson 7) | Spark runs on YARN. ApplicationMaster ≈ Spark driver, containers ≈ Spark executors |
| **Hive Metastore** (lesson 9) | Spark SQL reads Hive tables through the same Metastore |
| **Data locality, splits, shuffle** (lessons 3, 6) | Same ideas: Spark has partitions, tasks and shuffles |
| **Fault tolerance** | Different method: Spark remembers how each partition was built (its **lineage**) and recomputes lost ones, instead of rereading saved copies ⚠️ VERIFY wording; details in Chapter 8 |

So everything in lessons 3–7 still applies when you learn Spark.

---

## 6. Where MapReduce still lives

- **Old Hadoop clusters** still run MapReduce and Hive-on-MR jobs nobody has migrated.
- **Hive** could use MapReduce as its engine. Newer Hive uses **Tez** by default. MR has been deprecated as a Hive engine since Hive 2. On apache/hive:4.0.0 (2026-12-13), `hive.execution.engine` was `tez`. `SET hive.execution.engine=mr` still ran a query, but it printed *"Hive-on-MR is deprecated in Hive 2 and may not be available in the future versions"* (lesson 9).
- **The idea** is everywhere: map → shuffle → reduce is exactly what a Spark `groupBy`, a SQL `GROUP BY`, or a Snowflake aggregation does across many machines.

You learn MapReduce to understand what every distributed engine does underneath, not to write new MapReduce jobs.

---

## Common mistakes
1. **"Spark keeps everything in memory, so it never uses disk."** Wrong: shuffles write to disk, and data that doesn't fit spills to disk.
2. **"Spark replaced Hadoop."** It replaced *MapReduce*. Spark often ran on YARN and HDFS, and reads Hive tables.
3. **Quoting "100× faster" without the reason.** Explain the reasons: disk between steps, job chains, iteration.
4. **Thinking `filter()` runs immediately.** Spark is lazy: nothing runs until an action such as `count()` or `write`.

## Interview questions
1. Why is MapReduce slow for iterative and multi-step jobs?
2. What are a DAG and lazy evaluation in Spark, and why do they help?
3. Is Spark always faster than MapReduce? When is the gap small?
4. What did Spark reuse from the Hadoop ecosystem?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#08-why-spark-replaced-mapreduce))
1. A machine-learning job loops 20 times over a 500 GB dataset. Roughly how much data does MapReduce read from disk in total? How does Spark with caching reduce this?
2. Rewrite the lesson-6 *count of orders per city* job as one line of Spark SQL.
3. A pipeline has 4 MapReduce jobs in a chain. How many times is intermediate data written to HDFS (not counting the final output)? Why does that cost even more than it looks? (Hint: lesson 5.)

**Next:** [09-hive-architecture-and-metastore.md](09-hive-architecture-and-metastore.md)
