# 16: Practice Plan and Checklist

## 5-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lessons 01–02, lab 01 with the UI open | You can name every stage of the lab query and why it exists |
| 2 | Lessons 03–04, labs 03–04, exercises 4–9 | You can predict the join strategy and partition count before running |
| 3 | Lessons 05–07, labs 05 and 07, exercises 10–14 | You can explain salting and why AQE skew join needed bytes, not rows |
| 4 | Lessons 08–11, labs 08 and 10, exercises 15–20 | You can classify an OOM and spot four problems in a code review |
| 5 | Lesson 12: run the mini project, apply fixes one by one (exercise 21), write your story (exercise 22), interview questions | You can tell your story in 2 minutes with numbers |

## Roadmap checklist (Chapter 11)
### 11.1 Reading the Spark UI
- [ ] Jobs, Stages, Tasks, Storage, Executors and SQL tabs → [01](01-spark-ui-tour.md)
- [ ] Spotting skew, spill and shuffle size → [01](01-spark-ui-tour.md), [05](05-detecting-skew.md)
- [ ] Reading physical plans (`explain()`) → [02](02-reading-physical-plans.md)

### 11.2 Partitioning
- [ ] `repartition` vs `coalesce` → [03](03-partitioning.md)
- [ ] `spark.sql.shuffle.partitions` → [03](03-partitioning.md)
- [ ] Choosing partition sizes (~128 MB) → [03](03-partitioning.md)

### 11.3 Joins
- [ ] Broadcast hash join vs sort-merge join vs shuffle hash join → [04](04-join-tuning.md)
- [ ] Broadcast threshold → [04](04-join-tuning.md)
- [ ] Join hints → [04](04-join-tuning.md)

### 11.4 Data skew
- [ ] Detecting skew → [05](05-detecting-skew.md)
- [ ] Salting technique → [06](06-fixing-skew-salting-aqe.md)
- [ ] AQE skew join handling → [06](06-fixing-skew-salting-aqe.md)

### 11.5 Adaptive Query Execution
- [ ] Coalescing shuffle partitions → [07](07-adaptive-query-execution.md)
- [ ] Switching join strategies at runtime → [07](07-adaptive-query-execution.md)
- [ ] Skew join optimization → [06](06-fixing-skew-salting-aqe.md), [07](07-adaptive-query-execution.md)

### 11.6 Memory & resources
- [ ] Executor memory, cores and overhead configuration → [08](08-executor-memory-and-oom.md)
- [ ] Memory management (storage vs execution) → [08](08-executor-memory-and-oom.md)
- [ ] `cache` vs `persist`, storage levels → [09](09-cache-persist-spill.md)
- [ ] OOM errors: causes and fixes → [08](08-executor-memory-and-oom.md)
- [ ] Spill to disk → [09](09-cache-persist-spill.md)

### 11.7 Other optimizations
- [ ] Predicate pushdown and column pruning → [10](10-pushdown-and-pruning.md)
- [ ] Avoiding `collect()`, `count()` misuse and Python UDFs → [11](11-other-optimizations.md)
- [ ] Photon engine (Databricks) → [11](11-other-optimizations.md) ⚠️ not runnable locally
- [ ] Dynamic partition pruning → [10](10-pushdown-and-pruning.md)

### Interview prep
- [ ] A measured "slow job to fast job" story → [12](12-mini-project-slow-to-fast.md)

## Self-check before moving on
- [ ] Given a stage's summary metrics, I can say "skew", "too many partitions", "spill" or "fine" in under a minute.
- [ ] I can read a physical plan bottom-up and point at every shuffle.
- [ ] I know the five settings I'd check first: AQE on, shuffle partitions, broadcast threshold, executor memory/cores/overhead, `maxPartitionBytes`.
- [ ] I never add memory before knowing why a task ran out.

Next chapter: [Chapter 12: Spark on Cloud, APIs & Integrations](../chapter-12-spark-cloud-apis-integrations/README.md)
