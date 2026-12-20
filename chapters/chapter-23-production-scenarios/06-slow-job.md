# 06: A 20-Minute Job Now Takes 2 Hours

> Performance regressions have a short list of usual causes: more data, skew, small files, spill, a plan change, or a cluster change. The answer shows a method: compare with a good run, find the slow stage and task, and match the evidence to a cause.

**Lab:** [project/labs/lab_05_slow_job.py](project/labs/lab_05_slow_job.py) · output [results/labs/lab_05_slow_job.txt](project/results/labs/lab_05_slow_job.txt) · deeper: Ch 11 (Spark performance tuning)

---

## 1. The reproduction
Same job, two months: last month uniform restaurants, this month 60% of 6M orders on restaurant 1 (a promotion). The join's tasks:
```
uniform: join tasks n=16, median ~372k rows, max ~511k rows (max/median 1x)
skewed:  join tasks n=16, median ~151k rows, max ~3.7M rows (max/median 25x)
```
One task does **25× the median work**, and a stage finishes only when its slowest task does. Fixes measured in the lab: AQE skew-join handling, and broadcasting the small dimension (which removes the skewed shuffle entirely). A second regression, 3,000 tiny files from an upstream writer change, scans ~3× slower until `OPTIMIZE`.

## 2. The answer
- **Clarify:** what changed (data volume, code deploy, cluster/runtime version, upstream writer)? Is it every run or some?
- **Contain:** if the SLA is at risk, give the run more resources temporarily and tell consumers; don't tune blindly in production.
- **Diagnose** (Spark UI, compared with a good run):
| Evidence | Likely cause | Fix |
|---|---|---|
| Input size grew 6× | more data | scale out; incremental processing; prune partitions |
| One task much longer than the median in a shuffle stage | **skew** | AQE skew join; broadcast the small side; salting; pre-aggregate |
| Thousands of tasks in the scan stage, tiny input per task | **small files** | compact (`OPTIMIZE`), fix the writer (lesson 09) |
| Spill (memory/disk) in the stage summary | partitions too big | more shuffle partitions / AQE coalescing; less data per row |
| A join changed from broadcast to sort-merge (SQL tab plan) | stats or threshold change | update stats, broadcast hint, check AQE |
| Long GC time | memory pressure | fewer cached DataFrames, more memory per core |
| Tasks waiting, few executors | cluster change, autoscaling, quota | cluster config, pool sizing |
- **Fix** the cause, then re-measure against the baseline.
- **Prevent:** record run metrics (duration, input rows/bytes, files, shuffle, spill) per run and alert on regressions (e.g. duration > 2× the 7-day median); performance tests on representative data before deploys.

## 3. Follow-ups
- *"AQE is on and it's still skewed."* AQE skew join works for sort-merge joins with skew thresholds; skewed aggregations/windows need salting or two-stage aggregation.
- *"How do you find the skewed key?"* `groupBy(key).count().orderBy(desc)` on the input (lab section 2).
- *"Same code, same data, slower?"* Cluster/runtime change, noisy neighbours, storage throttling, or a stats/plan change.

## Check yourself
1. Which single Spark UI metric points to skew?
2. Why does broadcasting the dimension fix this skew completely?
3. Name four things to compare with a good run.

---

**Next:** [07: Executor OOM Errors](07-executor-oom.md)
