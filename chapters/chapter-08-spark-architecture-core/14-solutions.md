# 14: Solutions

> Try first. Numbers come from [project/results/](project/results/) (PySpark 4.0.5, `local[4]`, 2026-12-15). Times on your machine will differ; plans, stage counts, task counts and answers shouldn't.

**Contents:** [Try-it solutions](#try-it-solutions) · [Exercise solutions](#exercise-solutions)

---

# Try-it solutions

## 01 Why Spark
1. `defaultParallelism` equals the number of CPU cores Spark sees with `local[*]` (e.g. 8 on an 8-core laptop). It's the default number of partitions for `parallelize` and the number of task slots.
2. Examples: a 200 MB CSV you're exploring (pandas is quicker to start and has more tooling); a small report feeding a chart; anything that needs a library with no Spark equivalent. Spark's start-up and scheduling overhead isn't worth it below a few GB.

## 02 Architecture
1. One row, `driver`, with all local cores. No separate executors in local mode.
2. 5 × 16 = 80 slots. 400 tasks / 80 = 5 waves × ~1 min ≈ **5 minutes** (a bit more for scheduling and stragglers).
3. `collect()` pulls the entire 50 GB result into the driver's memory, which is a few GB. Alternatives: write the result to storage (`df.write...`), aggregate further before collecting, use `take(n)`/`limit(n)` for samples, or `toLocalIterator()` to stream partitions one at a time.
4. A worker's tasks are re-run on other executors and lost data is recomputed from lineage. The driver holds the DAG, scheduler state and task tracking; there's no copy, so the application ends.

## 03 SparkSession vs SparkContext
1. Same object (`is` returns `True`). `getOrCreate()` returns the existing session; the new `appName` is ignored for the running context (Spark may log a warning that some configs didn't take effect).
2. The SparkContext owns the connection to the cluster manager and the executors. Two contexts would compete for and confuse ownership of executors, block managers and the UI; Spark allows one active SparkContext per JVM.
3. A notebook platform where several users share one cluster: each gets their own session (temp views, SQL settings) without starting new executors.

## 04 Lazy evaluation and the DAG
1. `show()` is also an action, but it only needs the first 20 rows; for queries without a global sort Spark can stop early (it runs a job on one partition, then more if needed). With this query's `orderBy` it still needs the sampling job plus the sort.
2. With ANSI mode on (Spark 4 default), casting `'Mumbai'` to int raises `CAST_INVALID_INPUT` at the action (`collect()`), not on the `withColumn` line. The stack trace points to the action.
3. Three times (once per action). Put `clean = clean.cache()` after building it (and `clean.unpersist()` after the write), or better, write `clean` once to a table and read the table for the other two.
4. `read.parquet` only reads metadata (file listing and a schema from a footer) to build a plan; no data is processed until an action.

## 05 Jobs, stages, tasks
1. With default settings, Spark chose a **BroadcastHashJoin**, but it broadcast the **orders** side (`BuildLeft`), not restaurants. The cached 400,000-order table had a known in-memory size under the 10 MB threshold, while the 6-row restaurants DataFrame (built from a Python list) had an *unknown* size that Spark treats as huge. Stages: 3 (one to build the broadcast, one map stage of 4 tasks shuffling just **6** partial sums, one reduce stage of 8). Lesson: broadcast decisions follow **size estimates**; use `F.broadcast(restaurants)` to say what you mean.
2. Narrow: `withColumn`, `coalesce(2)`, `union`. Wide: `distinct()`, `repartition("city")`, `orderBy`.
3. 4 stages. Tasks: 50 (read stage) + 200 + 200 + 200 = **650** (AQE off).
4. `groupBy` does a partial aggregate in each map task: 4 tasks × 4 cities = 16 rows cross the network. A sort-merge join must move every order to the task that holds its key; there's nothing to pre-aggregate.

## 06 Catalyst and Tungsten
1. No: Catalyst pushes the filter below the join either way, so both optimized plans are the same. That's the point of a declarative API.
2. `cast(order_ts as date) = '2026-03-01'` usually isn't pushed to Parquet (a function on the column hides it from the reader's min/max stats); `order_ts >= '2026-03-01'` is pushed as `GreaterThanOrEqual(order_ts, ...)`. Write filters on the raw column, or add a real date column.
3. In `formatted` mode, operators are numbered and a `WholeStageCodegen (n)` header groups them; the details section lists `[codegen id : n]` for each operator.
4. (1) No pushdown: the UDF filter read every row group (`PushedFilters: []`). (2) Every row is serialised to a Python worker and back (`BatchEvalPython`), and the operator breaks whole-stage codegen. Also: Catalyst can't reorder or simplify inside the function.

## 07 Deployment modes and spark-submit
1. With 2 threads, stages with 4–8 tasks run in 2–4 waves instead of 1–2, so it takes longer; how much depends on your CPU. (Local runs are dominated by start-up for small data.)
2. In client mode the driver is on your laptop, so every task launch, status update and result crosses the slow VPN link. Cluster mode puts the driver next to the executors.
3. ```bash
   spark-submit --master k8s://https://<api-server>:443 --deploy-mode cluster \
     --name foodrun-daily-report \
     --conf spark.executor.instances=5 --conf spark.executor.cores=2 --conf spark.executor.memory=4g \
     --conf spark.kubernetes.container.image=foodrun/spark:4.0 \
     --conf spark.kubernetes.namespace=data \
     local:///opt/app/pipeline/foodrun_daily_report.py --input s3a://foodrun/orders/2026-03-01/
   ```
   `local://` means "the file is already inside the image".
4. (a) Zip your package and pass `--py-files foodrun_utils.zip`; install `requests` in the cluster's base image or init script. (b) Pack a virtualenv with `venv-pack`/`conda-pack` and pass `--archives env.tar.gz#env --conf spark.pyspark.python=./env/bin/python`. On Databricks: cluster/job libraries or a wheel in a bundle.

## 08 RDDs and partitions
1. `[[1, 2], [3, 4, 5], [6, 7], [8, 9, 10], [11, 12]]` (sizes 2, 3, 2, 3, 2: Spark slices by position).
2. Two stages: the `+-` at `PairwiseRDD` marks the shuffle for `reduceByKey`. Stage 1 = read, split, filter, map, map-side combine; stage 2 = merge the shuffled partial counts.
3. Memory is far more expensive than disk, and most partitions are cheap to recompute. Lineage gives fault tolerance without tripling memory use; replication is optional (`MEMORY_ONLY_2`) for the rare cases it's worth it.
4. **4.** Eight 1.8 MB files are packed into splits up to `spark.sql.files.maxPartitionBytes` (128 MB), but Spark also aims for at least `defaultParallelism` (4) partitions, so it makes 4.

## 09 reduceByKey vs groupByKey
1. Measured with `city` as the key: `groupByKey` 2.1 MB, `reduceByKey` **2.6 KB** (about 800× less). With only 4 keys, each map task sends just 4 partial sums with `reduceByKey`, while `groupByKey` still ships all 1,000,000 amounts. The fewer the keys, the bigger the win.
2. ```python
   sums = pairs.aggregateByKey((0, 0), lambda acc, v: (acc[0] + v, acc[1] + 1),
                                       lambda a, b: (a[0] + b[0], a[1] + b[1]))
   avgs = sums.mapValues(lambda s: s[0] / s[1])
   ```
3. Subtraction isn't associative or commutative, so the result depends on how Spark groups values across partitions and in what order: different runs can give different answers.
4. When you need all values together and they can't be combined incrementally, e.g. building a sorted list of a customer's orders for sessionisation, and the number of values per key is bounded. Usually the DataFrame `collect_list` or a window function is better.

## 10 Broadcast and accumulators
1. It still works (the dict is captured in the closure). On a cluster, the 100 MB dict would be serialised into every one of 1,000 tasks: ~100 GB of task data instead of ~100 MB per executor.
2. The `map` runs once per action: `count()` and `saveAsTextFile()` each recompute it, so the accumulator is added twice. Fix: compute the count with a filter and `count()` (a real action), or `cache()` before the two actions, or count in a `foreach` action.
3. ```python
   rest = spark.createDataFrame([(k, v[0]) for k, v in RESTAURANTS.items()], "restaurant_id INT, name STRING")
   orders_df.join(F.broadcast(rest), "restaurant_id").groupBy("name").agg(F.sum("total_amount")).explain()
   ```
   The plan shows `BroadcastHashJoin ... BuildRight` and `BroadcastExchange`.

## 11 Why DataFrames
1. The UDF version is usually as slow as, or slower than, the RDD version: rows go to Python and back, and you lose codegen and pushdown.
2. `df.withColumn("amount_with_tax", F.col("total_amount") * 1.05)`.
3. Calling a rate-limited external API to enrich rows: `mapInPandas`/`foreachPartition` lets you open one HTTP session per partition, batch requests and control concurrency.

---

# Exercise solutions

## A. Architecture & execution

**A1.** Driver → cluster manager: resource request (d). Cluster manager → workers: start executors. Driver → executors: task code (a). Executor ↔ executor: shuffle data (b). Executors → driver: task status and the per-partition counts for `count()` (c), which the driver adds up.

**A2.** 8 × 15 = **120 slots**. 600 / 120 = 5 waves × 30 s ≈ **2.5 minutes**.

**A3.** Driver: (a), (d), (e). Executors: (b), (c) (in Python workers next to each executor), (f).

**A4.** Transformations: `select`, `filter`, `withColumn`, `groupBy().agg()`, `join`. Actions: `count`, `collect`, `show`, `take`, `write.save`. `show()` = action; `cache()` = lazy (marks only); `write.saveAsTable()` = action; `explain()` = neither (prints the plan, runs no job); `repartition(10)` = transformation (wide).

**A5.** The query ends with `orderBy`, which uses range partitioning. Spark first runs a sampling job to pick range boundaries, then the main job.

**A6.** Narrow: `filter`, `coalesce(10)`, `withColumn`, `union`, and the join with a 5 MB table (broadcast by default, so the big side doesn't shuffle). Wide: the 500 GB × 500 GB join, `repartition(10)`, `dropDuplicates`, `orderBy`.

**A7.** Query 2: each of 4 map tasks partially aggregates to one row per city: 4 × 4 = 16. Query 3: sort-merge join needs every order co-located with its restaurant, so all 400,000 orders were shuffled (plus 6 restaurant rows).

**A8.** 3 stages: read + partial aggregate (120 tasks), aggregate after shuffle (200), sort after shuffle (200) = **520 tasks**.

**A9.** Filter pushed below the join; unused columns pruned (including the never-used `big`); `isnotnull` filters added on join keys; projections collapsed. Pushdown + pruning save the most: only Mumbai orders, 3 columns wide, are joined.

**A10.** (a) Cluster mode: the job survives the client going away and the driver sits next to the executors. (b) Client mode: you need the driver's output in your terminal. (c) Client mode: the notebook process is the driver.

## B. RDDs & shared variables

**B1.**
```python
lines = sc.textFile("work/lab08_notes.txt")
top = (lines.flatMap(str.split).map(lambda w: (w, 1)).reduceByKey(lambda a, b: a + b)
            .takeOrdered(3, key=lambda kv: -kv[1]))
# DataFrame
(spark.read.text("work/lab08_notes.txt")
   .select(F.explode(F.split("value", " ")).alias("w"))
   .groupBy("w").count().orderBy(F.desc("count")).show(3))
```
"order", "note:", "no", "onion", "please" each appear 100,000 times; the top 3 among ties depend on ordering. (Every line has these words; the number token is unique per line.)

**B2.** `map` returns one output per input; `flatMap` returns zero or more and flattens. For `["a b", "c"]`, `map(split)` gives 2 elements (two lists), `flatMap(split)` gives 3 words.

**B3.** 2.5 MB / 281.6 KB ≈ **9×**. PySpark pickles pairs into batches before they reach the JVM shuffle, so Spark counts batches (576), not pairs.

**B4.**
```python
pairs = orders_rdd.map(lambda r: (r[4], r[9]))
avg = (pairs.aggregateByKey((0, 0), lambda a, v: (a[0] + v, a[1] + 1), lambda a, b: (a[0] + b[0], a[1] + b[1]))
            .mapValues(lambda s: s[0] / s[1]))
```
Compare with `df.groupBy("restaurant_id").agg(F.avg("total_amount"))`; they should match to floating-point precision.

**B5.** The function must be **associative** (and in practice commutative), because Spark combines values in any grouping and order across partitions. Subtraction isn't, so results vary.

**B6.** DataFrame, with a broadcast hash join (`F.broadcast(countries)`): the 50 MB table goes to each executor once; the 2 billion clicks never shuffle.

**B7.** The accumulator was updated in a transformation that ran once per action: two actions = counted twice. Fixes: cache the RDD before the actions, or compute bad rows explicitly (`raw.filter(is_bad).count()` or write them to a quarantine table).

**B8.** The RDD's lineage: each parent RDD, partition counts, and where it was created. An indentation change with `+-` marks a shuffle dependency, i.e. a stage boundary.

## C. Design & troubleshooting

**C1.** The RDD version converts every Parquet row into a Python tuple and runs every lambda in Python workers, so CPU and serialisation cost dominate. Its shuffles are small because `reduceByKey` combines on the map side. The DataFrame version reads only needed columns and runs in generated JVM code, so it's faster even with slightly more shuffle data.

**C2.** 5 shuffle stages × 200 reduce tasks = 1,000. The remaining 18 are map-side stages reading the 4 input partitions (several scans of the same data, a few tasks each) plus small final stages.

**C3.** Aim for ~100–200 MB per shuffle partition: 2 TB / 200 MB ≈ **10,000** partitions (often written as 2,000–10,000 depending on the shuffle size, which is usually smaller than input). Also: turn on AQE (coalescing and skew handling), check for skew, filter and project before the shuffle, and broadcast small sides.

**C4.** `.master("local[*]")` in code overrides `--master yarn` from `spark-submit` (code settings beat submit flags), so the app ran in local mode on the driver machine. Remove `.master()` from production code.

**C5.** Write the result to a table/file and read it with pandas in chunks; aggregate in Spark first so the result is small; use `df.limit(n).toPandas()` for a sample; or `toLocalIterator()`. With Arrow on, `toPandas()` is faster but still needs the memory.

**C6.** Serverless runs over Spark Connect, which has no `SparkContext`/RDD API. Rewrite with DataFrames: `spark.createDataFrame(data, schema)` instead of `parallelize`; `F.broadcast` joins instead of `sc.broadcast`.

**C7.** "The job has to put all records for each customer in one place before it can add them up. With `groupByKey`, every single record travels across the network, and one machine has to hold all records of its customers in memory at once. Adding machines adds more senders but the same amount of data still has to move, and the busiest machine is still the bottleneck. Changing the method so each machine first adds up its own records (`reduceByKey`) cuts the traffic by 9× in our test."

---

**Next:** [15: Interview Questions: Spark Architecture & Core](15-interview-questions.md)
