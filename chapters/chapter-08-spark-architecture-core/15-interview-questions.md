# 15: Interview Questions: Spark Architecture & Core

> **40 questions** with answers to say out loud. 🟢 basic · 🟡 intermediate · 🔴 senior. Bracket = lesson.

---

## A. Architecture (Q1–Q10)

**Q1 🟢 Explain Spark's architecture.** *(02)*
A Spark application has one **driver** and many **executors**. The driver runs your program, builds the DAG, splits it into stages and tasks, and schedules tasks. Executors are JVM processes on worker nodes that run tasks in parallel (one per core), cache data and exchange shuffle data. A **cluster manager** (YARN, Kubernetes, Standalone, or Databricks) allocates the executors.

**Q2 🟢 What does the driver do? What happens if it fails?** *(02)*
Plans the job, schedules tasks, tracks their status, collects action results, hosts the UI. If it fails, the whole application fails, because all the plan and scheduling state lives there.

**Q3 🟡 What happens if an executor fails?** *(02, 08)*
Its tasks are rescheduled on other executors; lost cached partitions and shuffle outputs are recomputed from lineage. Tasks are retried up to `spark.task.maxFailures` (4).

**Q4 🟡 How many tasks run in parallel?** *(02)*
Executors × cores per executor (task slots). 10 executors × 4 cores = 40 concurrent tasks. A stage with 400 tasks runs in ~10 waves.

**Q5 🟢 SparkSession vs SparkContext?** *(03)*
SparkContext is the original low-level entry point for RDDs and the cluster connection, one per JVM. SparkSession (Spark 2.0+) is the unified entry point for DataFrames, SQL and config, and wraps the SparkContext. Many sessions can share one context.

**Q6 🟡 Client vs cluster deploy mode?** *(07)*
Client: driver runs where you launched `spark-submit`; good for interactive work. Cluster: driver runs inside the cluster; the job survives the client disconnecting and the driver is close to executors. Use cluster mode for production.

**Q7 🟢 Name the cluster managers.** *(07)*
Local (no cluster), Standalone, YARN, Kubernetes; Databricks has its own. Mesos was removed in Spark 4.

**Q8 🟡 Important spark-submit options?** *(07)*
`--master`, `--deploy-mode`, `--driver-memory`, `--executor-memory`, `--executor-cores`, `--num-executors` (or dynamic allocation), `--conf`, `--py-files`, `--packages`, `--jars`, `--files`, `--archives`.

**Q9 🟡 What is dynamic allocation?** *(07)*
Spark adds executors when tasks are pending and removes idle ones, within min/max bounds. Needs shuffle data to survive executor removal (external shuffle service or shuffle tracking).

**Q10 🔴 What is Spark Connect and why does it matter?** *(01, 03)*
A client-server protocol (gRPC) where a thin client sends unresolved plans to a remote Spark driver. Databricks serverless and Databricks Connect use it. DataFrame and SQL APIs work; SparkContext and RDDs don't, which is another reason to write DataFrame code.

---

## B. Execution model (Q11–Q22)

**Q11 🟢 Transformations vs actions?** *(04)*
Transformations (`filter`, `select`, `groupBy`, `join`) are lazy and return a new DataFrame/RDD. Actions (`count`, `collect`, `show`, `write`) trigger a job and return a value or write output.

**Q12 🟢 What is lazy evaluation and why is it useful?** *(04)*
Spark records transformations and runs nothing until an action. This lets Catalyst optimise the whole pipeline, pipeline narrow steps together, skip unneeded data, and recompute lost partitions from lineage.

**Q13 🟢 What is the DAG?** *(04)*
The directed acyclic graph of transformations that produce a result. The DAG scheduler splits it into stages at shuffle boundaries and submits each stage's tasks.

**Q14 🟢 Job vs stage vs task?** *(05)*
A job per action; stages within a job separated by shuffles; tasks within a stage, one per partition, each on one core.

**Q15 🟢 Narrow vs wide transformations?** *(05)*
Narrow: each output partition depends on one input partition (filter, map, withColumn, union, coalesce); no data movement; pipelined in one stage. Wide: output partitions depend on many input partitions (groupBy, join, distinct, orderBy, repartition); requires a shuffle and starts a new stage.

**Q16 🟡 What happens during a shuffle?** *(05)*
Map tasks partition their output by key into N buckets and write them to local disk; reduce tasks fetch their bucket from every map task over the network. Costs: serialisation, disk I/O, network, many small fetches; and it's where skew hurts.

**Q17 🟡 What decides the number of tasks in a stage?** *(05, 08)*
The number of partitions: for file scans, input splits (`spark.sql.files.maxPartitionBytes`, 128 MB); after a DataFrame shuffle, `spark.sql.shuffle.partitions` (200 by default) or AQE's coalesced count; for RDDs, the parent's partitions or the number you pass.

**Q18 🟡 Why is the default of 200 shuffle partitions often wrong?** *(12)*
It ignores data size. Small data → hundreds of near-empty tasks (my test: 1,018 tasks and 1.9× slower than 8 partitions). Huge data → partitions of many GB that spill. Size it (~100–200 MB per partition) or rely on AQE coalescing.

**Q19 🟡 What does cache() do? Is it lazy?** *(04)*
Marks a DataFrame to be stored in executor memory (and disk, `MEMORY_AND_DISK` for DataFrames) the first time an action computes it. Yes, lazy. Use it for expensive data reused by several actions; `unpersist()` afterwards.

**Q20 🟡 What's in a physical plan and how do you read it?** *(04, 06)*
Operators bottom-up: scans, filters, projects, aggregates, joins, `Exchange` (shuffle), `Sort`. `*(n)` marks whole-stage codegen blocks. Each `Exchange` is a stage boundary. `explain("formatted")` is easiest to read.

**Q21 🔴 Why can an error show up at a different line than the bug?** *(04)*
Transformations are lazy; data-dependent errors (bad casts, divide by zero in ANSI mode, UDF exceptions) occur only when an action executes the plan, so the stack trace points at the action.

**Q22 🔴 Why did collect() trigger two jobs?** *(04)*
Operations like `orderBy` need range partitioning; Spark runs a sampling job first to compute range boundaries. Broadcast joins and some subqueries also add jobs.

---

## C. Catalyst & Tungsten (Q23–Q29)

**Q23 🟢 What is Catalyst?** *(06)*
Spark SQL's optimizer. Parses the query, resolves names and types against the catalog, applies rule-based optimisations (predicate pushdown, column pruning, constant folding, filter combination, join reordering with CBO), then chooses a physical plan.

**Q24 🟢 Name the four plans.** *(06)*
Parsed (unresolved) logical, analyzed logical, optimized logical, physical.

**Q25 🟡 What are predicate pushdown and column pruning?** *(06)*
Pushdown moves filters as close to the source as possible, into the Parquet/Delta/JDBC reader, so it can skip data using stats. Pruning reads only needed columns (`ReadSchema`). Both reduce I/O dramatically for columnar formats.

**Q26 🟡 Why do Python UDFs hurt performance?** *(06, 11)*
Catalyst can't see inside them, so no pushdown or reordering; rows are serialised to a Python worker and back; they break whole-stage codegen. In my lab, the UDF filter had `PushedFilters: []`.

**Q27 🟡 What is Tungsten?** *(06)*
Spark's execution engine improvements: compact binary row format and off-heap memory management, cache-aware algorithms, and whole-stage code generation that fuses operators into one generated function per stage.

**Q28 🟡 What is whole-stage code generation?** *(06)*
Instead of iterating rows through a chain of operator objects, Spark generates and compiles a single Java function for a pipeline of operators (scan → filter → project → partial aggregate), removing virtual calls. Shown as `*(n)` in plans.

**Q29 🔴 CBO vs AQE?** *(06)*
CBO uses precomputed table statistics to choose plans before running. AQE re-optimises at runtime using actual shuffle statistics: coalescing partitions, switching to broadcast joins, splitting skewed partitions. AQE is on by default since 3.2; CBO is off by default in OSS.

---

## D. RDDs (Q30–Q37)

**Q30 🟢 What is an RDD?** *(08)*
A Resilient Distributed Dataset: an immutable, partitioned collection of objects, computed lazily, that can be rebuilt from its lineage after failures.

**Q31 🟡 What is lineage?** *(08)*
The record of transformations that produced an RDD. Spark uses it to recompute lost partitions instead of replicating data. `toDebugString()` shows it; `checkpoint()` truncates it.

**Q32 🟢 map vs flatMap?** *(09)*
`map` returns exactly one output per input; `flatMap` returns zero or more and flattens them (e.g. lines → words).

**Q33 🟢 reduceByKey vs groupByKey?** *(09)*
`reduceByKey` combines values per key inside each map task before the shuffle, so at most one record per key per partition moves; `groupByKey` shuffles every value and builds full lists in memory. In my lab: 281.6 KB vs 2.5 MB shuffle for the same answer. Prefer `reduceByKey`/`aggregateByKey`.

**Q34 🟡 reduceByKey vs aggregateByKey vs combineByKey?** *(09)*
`reduceByKey`: same type in and out, one function. `aggregateByKey`: a zero value plus separate within-partition and across-partition functions, so the result type can differ (e.g. (sum, count)). `combineByKey`: the general form with a create-combiner function; the others are built on it.

**Q35 🟡 What are broadcast variables?** *(10)*
Read-only values shipped once per executor and cached, instead of with every task. Used for lookup tables. The DataFrame equivalent is a broadcast join.

**Q36 🟡 What are accumulators and what's the catch?** *(10)*
Add-only shared variables that tasks update and the driver reads, for counters and debugging. Updates in transformations can be applied more than once (re-computation, retries, speculative tasks); only updates in actions are exactly-once. My lab counted 4,000 instead of 2,000.

**Q37 🟡 Why prefer DataFrames over RDDs?** *(11)*
Catalyst optimisation, Tungsten execution, no Python serialisation for built-in functions, schema-aware code, available over Spark Connect. In my project, the same report was 2.6× faster as a DataFrame.

---

## E. Scenarios (Q38–Q40)

**Q38 🔴 A job's first stage has only 1 task and takes forever. Why?** *(02, 08)*
The input isn't splittable or is one partition: a single gzipped file, a JDBC read without partitioning options, or `coalesce(1)` upstream. Fix the source (more files, splittable format), use JDBC `partitionColumn`, or `repartition` after reading.

**Q39 🔴 Your job uses `collect()` to loop over rows and call an API. What's wrong and what would you do?** *(02, 11)*
It pulls all data to the driver (OOM risk) and does the API calls serially in one process. Use `foreachPartition` or `mapInPandas` so executors call the API in parallel with per-partition sessions, batching and rate limits.

**Q40 🔴 Walk me through what happens when you run `df.groupBy("city").count().show()`.** *(04, 05, 06)*
The driver builds a logical plan, Catalyst optimises it, the planner produces a physical plan with a partial `HashAggregate`, an `Exchange hashpartitioning(city, N)` and a final `HashAggregate`. `show()` triggers a job; the DAG scheduler makes two stages. Stage 1 tasks (one per input split) read the data, partially count per city and write shuffle files. Stage 2 tasks fetch their city buckets from every map task, finish the counts, and the driver collects the first 20 rows and prints them.

---

## Rapid-fire

| Question | Answer |
|---|---|
| Default `spark.sql.shuffle.partitions` | 200 |
| Default task retries | 4 (`spark.task.maxFailures`) |
| Default broadcast join threshold | 10 MB |
| Default file split size for DataFrames | 128 MB (`spark.sql.files.maxPartitionBytes`) |
| Spark UI port | 4040 |
| Marker for codegen in plans | `*(n)` |
| The operator that means "shuffle" | `Exchange` |
| One SparkContext per... | JVM / driver |
| AQE on by default since | Spark 3.2 |
| Removed cluster manager in Spark 4 | Mesos |

---

**Next:** [16: 1-Week Practice Plan & Completion Checklist](16-practice-plan-and-checklist.md)
