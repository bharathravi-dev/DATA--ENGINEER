# 05: Jobs, Stages, Tasks, and Narrow vs Wide Transformations ⭐⭐

> This is the most important lesson in the chapter. An **action** creates a **job**. Spark cuts the job into **stages** wherever data must move between machines (a **shuffle**), and each stage runs as many **tasks** as it has partitions. Transformations that don't move data are **narrow**; ones that do are **wide**. The lab runs three queries and reads the real stage, task and shuffle numbers from Spark.

## What you'll learn
- The hierarchy: application → job → stage → task
- Narrow vs wide, with the classic list
- What a shuffle physically does, and why it's expensive
- How to count stages from a plan (`Exchange` = shuffle boundary)
- Real numbers: 1 stage / 0 bytes, 2 stages / 1 KB, 4 stages / 2.4 MB

**Lab:** [project/labs/lab_05_jobs_stages_tasks.py](project/labs/lab_05_jobs_stages_tasks.py) · output in [results/labs/lab_05_jobs_stages_tasks.txt](project/results/labs/lab_05_jobs_stages_tasks.txt)

---

## 1. The hierarchy

```
Application (one SparkSession, one driver)
└── Job        one per action (sometimes more: sampling, broadcast, subqueries)
    └── Stage  a chain of narrow steps that run together; a new stage starts after every shuffle
        └── Task   one per partition of that stage; runs on one core
```

You'll see exactly these words in the Spark UI's **Jobs** and **Stages** tabs (Ch 11).

---

## 2. Narrow vs wide

**Narrow:** each output partition depends on **one** input partition. No data moves between executors. Many narrow steps are **pipelined** into one stage: each task reads a partition and pushes rows through all of them.

**Wide:** an output partition needs data from **many** input partitions. All rows with the same key must end up together, so data is **shuffled** across the network. A wide step ends one stage and starts the next.

```
   NARROW (filter, map, withColumn)            WIDE (groupBy, join, distinct, orderBy)
   part 0 ──► part 0                            part 0 ──┐  ┌──► part A (all "Mumbai")
   part 1 ──► part 1                            part 1 ──┼──┼──► part B (all "Chennai")
   part 2 ──► part 2                            part 2 ──┘  └──► part C (all "Bangalore")
   no network, same stage                       every input can send to every output: SHUFFLE
```

| Narrow | Wide |
|---|---|
| `select`, `filter`, `withColumn`, `drop`, `cast` | `groupBy().agg()`, `distinct`, `dropDuplicates` |
| `map`, `flatMap`, `mapPartitions` (RDD) | `join` (unless one side is broadcast) |
| `union` | `orderBy` / `sort` (global sort) |
| `coalesce(n)` (merges partitions without a full shuffle) | `repartition(n)`, `repartition(col)` |
| `sample` | RDD: `reduceByKey`, `groupByKey`, `sortByKey`, `join` |
| Broadcast hash join (small side sent to every executor) | Window functions with `partitionBy` |

---

## 3. What a shuffle does

```
Stage N (map side)                                     Stage N+1 (reduce side)
task 0: read partition 0 → hash(city) % 8 → write 8 buckets to local disk ─┐
task 1: read partition 1 → hash(city) % 8 → write 8 buckets              ─┼─► task k: fetch bucket k from
task 2: ...                                                               ─┘   EVERY map task over the network
```

1. **Shuffle write:** each map task splits its rows by key into `spark.sql.shuffle.partitions` buckets (for DataFrames) and writes them to local disk (serialized, compressed).
2. **Shuffle read:** each reduce task fetches its bucket from every map task.

Why it's expensive: serialisation, disk writes, network transfer, and `M × R` small fetches (M map tasks × R reduce tasks). It's also where **skew** shows up: if one key has most rows, one reduce task gets most of the data (Ch 11).

The number of reduce-side tasks for DataFrames is `spark.sql.shuffle.partitions` (default **200**; the labs set 8). With **AQE** on (the default since Spark 3.2), Spark merges small shuffle partitions at runtime. The mini project shows both (lesson 12).

---

## 4. The lab: three queries

400,000 orders cached in 4 partitions; `spark.sql.shuffle.partitions = 8`; AQE off so plans stay simple; broadcast joins off to force a shuffle join.

**Query 1: narrow only**
```
== 1. narrow only: filter + withColumn ==
    Exchange operators in plan: 1
      +- Exchange RoundRobinPartitioning(4), REPARTITION_BY_NUM
    stage 4   tasks=4   shuffle write=0 B       shuffle read=0 B       records shuffled=0
```
One stage, 4 tasks (one per partition), **no shuffle**. The one `Exchange` in the plan is the `repartition(4)` inside the *cached* data's plan; since the cache is already filled, it isn't re-run.

**Query 2: one wide step**
```
== 2. one wide step: groupBy(city) ==
    Exchange operators in plan: 2
      +- Exchange hashpartitioning(city#3, 8), ENSURE_REQUIREMENTS
    stage 6   tasks=4   shuffle write=1.0 KB    shuffle read=0 B       records shuffled=16
    stage 7   tasks=8   shuffle write=0 B       shuffle read=1.0 KB    records shuffled=0
```
Two stages: 4 map tasks, then **8 reduce tasks** (the shuffle partitions setting). Only **16 records** were shuffled for 400,000 orders: each of 4 map tasks pre-aggregated its rows to one per city (4 cities × 4 tasks = 16). This is the partial aggregation from lesson 04.

**Query 3: join, then groupBy**
```
== 3. two wide steps: join restaurants, then groupBy(name) ==
    Exchange operators in plan: 4
      +- Exchange hashpartitioning(name#325, 8)
      :  +- Exchange hashpartitioning(restaurant_id#4, 8)
      +- Exchange hashpartitioning(restaurant_id#324, 8)
    stage 9   tasks=4   shuffle write=480 B     records shuffled=6         ← restaurants (6 rows)
    stage 10  tasks=4   shuffle write=2.4 MB    records shuffled=400000    ← ALL orders move
    stage 11  tasks=8   shuffle read=2.4 MB     shuffle write=439 B        ← join, then partial agg
    stage 12  tasks=8   shuffle read=439 B                                 ← final agg
```
A sort-merge join must bring every order with `restaurant_id = 3` to the same task as restaurant 3, so **all 400,000 orders were shuffled** (2.4 MB). Joins can't pre-aggregate the way `groupBy` can. If Spark had **broadcast** the 6-row restaurants table instead (the default for small tables), stages 9 and 10 would disappear: no shuffle of orders at all (Ch 11).

---

## 5. Counting stages from a plan

Rule of thumb: **number of stages ≈ number of `Exchange` operators + 1** for a simple linear query, more for joins (each side of a shuffle join is its own map stage). In the Spark UI's **SQL** tab, each `Exchange` box is a shuffle; the DAG visualisation in the **Stages** tab shows the boundaries.

---

## Try it
1. Run the lab with `spark.sql.autoBroadcastJoinThreshold` left at its default (remove the `conf=`). How many stages does query 3 have now, and how many records are shuffled?
2. Classify as narrow or wide: `df.withColumn("x", F.upper("city"))`, `df.distinct()`, `df.coalesce(2)`, `df.repartition("city")`, `df.union(df2)`, `df.orderBy("order_ts")`.
3. A job has 3 shuffles in a straight line. How many stages? If each shuffle uses 200 partitions and the input has 50 files, how many tasks in total?
4. Why did query 2 shuffle only 16 records while query 3 shuffled 400,000?

Solutions: [14-solutions.md](14-solutions.md#05-jobs-stages-tasks).

---

**Next:** [06: The Catalyst Optimizer and the Tungsten Engine](06-catalyst-and-tungsten.md)
