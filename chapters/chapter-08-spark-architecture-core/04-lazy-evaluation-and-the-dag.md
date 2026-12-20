# 04: Lazy Evaluation, Transformations, Actions and the DAG ⭐

> In Spark, most lines of code **do nothing** when they run. `filter`, `withColumn`, `groupBy` and `join` only describe what you want. The work happens when you call an **action** like `count()`, `collect()` or `write`. Understanding this explains why errors appear "on the wrong line", why the same DataFrame can be computed twice, and how Spark optimises whole pipelines.

## What you'll learn
- Transformations vs actions, with a list of each
- What the **DAG** (directed acyclic graph) is
- The lab: 5 transformations take 0 jobs; one action runs 2
- Why using a DataFrame twice computes it twice, and what `cache()` changes
- Why laziness is a feature (optimisation, fault tolerance)

**Lab:** [project/labs/lab_04_lazy_dag.py](project/labs/lab_04_lazy_dag.py) · output in [results/labs/lab_04_lazy_dag.txt](project/results/labs/lab_04_lazy_dag.txt)

---

## 1. Transformations vs actions

| Transformations (lazy: return a new DataFrame/RDD) | Actions (run a job: return a value or write data) |
|---|---|
| `select`, `filter`/`where`, `withColumn`, `drop` | `count()`, `collect()`, `take(n)`, `first()`, `show()` |
| `groupBy().agg()`, `join`, `union`, `distinct` | `write...save()` / `saveAsTable()` |
| `orderBy`, `repartition`, `coalesce` | `foreach`, `foreachPartition` |
| RDD: `map`, `flatMap`, `filter`, `reduceByKey` | RDD: `reduce`, `saveAsTextFile`, `countByKey` |

A good test: *does it give me back a DataFrame?* Then it's a transformation.

---

## 2. The lab: nothing happens until the action

```python
df = (orders
      .filter(F.col("status") == "DELIVERED")
      .withColumn("amount_with_tax", F.col("total_amount") * 1.05)
      .filter(F.col("city").isin("Mumbai", "Bangalore"))
      .groupBy("city").agg(F.round(F.sum("amount_with_tax"), 0).alias("revenue"))
      .orderBy("city"))
rows = df.collect()
```

```
== 1. Build transformations ==
    5 transformations built in 0.574 s; jobs run so far: 0

== 2. Now an action ==
    collect() took 4.64 s; jobs run so far: 2
      Bangalore      25050371
      Mumbai         30988045
```

- Building the plan ran **zero** Spark jobs. The 0.57 s is Python and the driver checking column names and types (analysis), not processing data.
- `collect()` ran **2 jobs**. Why two? `orderBy` needs **range partitioning**: Spark first runs a small job to sample the data and find split points, then the real job. Some operations add jobs like this; most queries are one job per action.

**Consequence:** an error in a transformation (say, a bad cast that fails on some rows) often only shows up at the action, and the stack trace points at the `collect()` line, not the line with the bug. Column-name typos, however, fail immediately, because analysis happens when you build each step.

---

## 3. The DAG

Spark records every transformation as a node in a graph that only points forward (directed, no cycles):

```
orders ─► filter(status) ─► withColumn(tax) ─► filter(city) ─► groupBy(city) ─► orderBy(city) ─► collect
          └──────────────── narrow: stage 1 ─────────────────┘  └─ shuffle ─┘   └─ shuffle ─┘
```

When an action arrives, the driver hands the DAG to the planner, which:
1. **Optimises** it (Catalyst, lesson 06): here it merged the two filters into one.
2. Cuts it into **stages** at every shuffle (lesson 05).
3. Turns each stage into **tasks**, one per partition, and schedules them.

The real plan from the lab, read bottom-up:

```
*(3) Sort [city ASC NULLS FIRST]
+- Exchange rangepartitioning(city ASC NULLS FIRST, 8)            ← shuffle for orderBy
   +- *(2) HashAggregate(keys=[city], functions=[sum(amount_with_tax)])
      +- Exchange hashpartitioning(city, 8)                         ← shuffle for groupBy
         +- *(1) HashAggregate(keys=[city], functions=[partial_sum(amount_with_tax)])
            +- *(1) Project [city, (cast(total_amount as double) * 1.05) AS amount_with_tax]
               +- *(1) Filter (isnotnull(status) AND ((status = DELIVERED) AND city IN (Mumbai,Bangalore)))
                  +- *(1) Scan ExistingRDD[...]
```

Notice: one `Filter` with both conditions (Spark combined them), and a `partial_sum` **before** the shuffle so each task sends only one row per city across the network (lesson 09 explains why that matters).

---

## 4. Two actions = two computations (unless cached)

```
== 4. Two actions on the same DataFrame ==
    two count() calls without cache -> 2 new jobs (all the work, twice)
    with cache()                    -> 3 new jobs; 2nd count read cached data
    storage level: Disk Memory Deserialized 1x Replicated
```

A DataFrame is a **recipe**, not a result. Each action re-runs the recipe from the source. With `cache()`:
- `cache()` itself is lazy: it only marks the DataFrame.
- The first action computes it and stores the partitions in executor memory (spilling to disk if needed: `MEMORY_AND_DISK` is the default for DataFrames). That first count needed 2 jobs here (the sort's sampling job again).
- Later actions read the cached partitions: 1 cheap job.

Cache when a DataFrame is **reused** and **expensive** to compute (e.g. a cleaned table used by three aggregations). Don't cache everything: it uses executor memory that joins and aggregations need (Ch 11). Call `unpersist()` when done.

---

## 5. Why lazy is good

| Benefit | Example |
|---|---|
| Whole-pipeline optimisation | Filters pushed down to the file scan; unused columns never read (lesson 06) |
| Fewer passes over data | Several narrow steps run together in one task, row by row |
| Fault tolerance | A lost partition is recomputed from the recorded steps (lineage, lesson 08) |
| Nothing wasted | `df.limit(10).show()` can stop after reading a little |

---

## Try it
1. Run the lab. Add `.show()` instead of `collect()`. How many jobs now, and why might `show()` run fewer tasks?
2. Write a transformation with a bug that only appears at the action (hint: `F.col("city").cast("int")` with `spark.sql.ansi.enabled=true`, the Spark 4 default). On which line does the error appear?
3. A notebook does `clean = raw.filter(...).join(...)`, then `clean.count()`, `clean.groupBy("city").count().show()` and `clean.write.saveAsTable(...)`. How many times is the join computed? Where would you put `cache()`?
4. Explain to a friend why `df = spark.read.parquet("s3://huge")` returns instantly.

Solutions: [14-solutions.md](14-solutions.md#04-lazy-evaluation-and-the-dag).

---

**Next:** [05: Jobs, Stages, Tasks, and Narrow vs Wide Transformations](05-jobs-stages-tasks-narrow-vs-wide.md)
