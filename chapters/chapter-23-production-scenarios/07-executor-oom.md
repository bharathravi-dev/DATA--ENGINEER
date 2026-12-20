# 07: Executor OOM Errors

> "Container killed by YARN for exceeding memory limits", "ExecutorLostFailure ... OOMKilled", "java.lang.OutOfMemoryError: Java heap space". Adding memory is the last answer, not the first. Find which JVM died, which stage and task, and the pattern that made one task need so much memory.

**Lab:** [project/labs/lab_06_executor_oom.py](project/labs/lab_06_executor_oom.py) · output [results/labs/lab_06_executor_oom.txt](project/results/labs/lab_06_executor_oom.txt)

---

## 1. The reproduction (on a deliberately small 1 GB JVM)
1. **Driver:** `collect()` on 3M rows fails with `Total size of serialized results ... is bigger than spark.driver.maxResultSize`: the guard that turns a driver crash into a clear error.
2. **One huge group:** `collect_list` per restaurant with 60% of rows on one key puts a 1.8M-element array in **one task**; it spills (118 MB to memory, 11 MB to disk here) and at production size dies.
3. **The fix:** aggregate what you need (`count`, `approx_count_distinct`) instead of materialising per-key lists: no spill.
4. **Spill as the warning:** the same sort in 2 tasks spills 302 MB; in 32 tasks about half that. Smaller partitions, less memory per task.

## 2. The answer
- **Clarify:** driver or executor? Every run or after data growth? Which stage?
- **Contain:** rerun with more memory **only** to meet today's SLA, and say it's temporary.
- **Diagnose:**
| Where | Typical cause |
|---|---|
| Driver | `collect()`/`toPandas()` on big data; broadcasting a large table; huge query plans; too many files/partitions tracked |
| One executor task | skewed key in join/groupBy/window; giant arrays (`collect_list`), exploding rows |
| All tasks | partitions too large (too few shuffle partitions), wide rows, too many cores per executor sharing memory |
| Container killed but heap fine | off-heap: Python UDF workers, Arrow buffers, native libraries → `memoryOverhead` |
  Evidence: the stage and task in the Spark UI, spill and GC time, executor logs (the exit code, "OOMKilled").
- **Fix the cause:** skew handling (lesson 06), more/smaller partitions (AQE), no collect, `approx_*` functions, select fewer columns earlier, vectorised (pandas/Arrow) UDFs or built-ins instead of Python UDFs, unpersist caches.
- **Then tune:** `spark.executor.memory`, `spark.executor.memoryOverhead`, fewer cores per executor (more memory per task), `spark.sql.shuffle.partitions`.
- **Prevent:** guardrails (`maxResultSize`, broadcast thresholds), code review for `collect`/`toPandas`, run-metric alerts on spill.

## 3. Follow-ups
- *"OOM only on the 1st of the month."* Monthly data volume or a skewed key that day (e.g. a payroll batch); look at task-level input for that run.
- *"PySpark UDF OOM?"* Python workers live outside the JVM heap: raise overhead, use Arrow batch size limits, or replace with built-ins.
- *"Broadcast join OOM?"* The "small" side grew; lower `autoBroadcastJoinThreshold` or remove the hint.

## Check yourself
1. How do you tell a driver OOM from an executor OOM?
2. Why does `collect_list` on a skewed key fail even with plenty of total cluster memory?
3. What's `memoryOverhead` for?

---

**Next:** [08: Duplicate Records in the Target Table](08-duplicates-in-target.md)
