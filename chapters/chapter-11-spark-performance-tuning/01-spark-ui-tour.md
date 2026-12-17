# 01: Reading the Spark UI ⭐

> Tuning starts with evidence, and the evidence is in the Spark UI. This lesson is a tour of its tabs and the handful of numbers that matter. The labs read the same numbers through the UI's REST API, so every figure in this chapter comes from Spark itself, not from guesses.

## What you'll learn
- What each tab is for: Jobs, Stages, Tasks, Storage, Environment, Executors, SQL / DataFrame
- The five numbers to check on every slow stage
- How to spot skew, spill and shuffle size in seconds
- How to open the UI locally, on Databricks, EMR and after a job finished (History Server)

**Lab:** [project/labs/lab_01_spark_ui_and_plans.py](project/labs/lab_01_spark_ui_and_plans.py) · output in [results/labs/lab_01_spark_ui_and_plans.txt](project/results/labs/lab_01_spark_ui_and_plans.txt)

---

## 1. Opening it
| Where | How |
|---|---|
| Local / labs | http://localhost:4040 while the app runs (4041, 4042… if the port is busy). The labs print the URL; add `input()` before `spark.stop()` to keep it open |
| Databricks | Cluster → Spark UI tab, or the "View" link under a notebook cell's Spark Jobs |
| EMR / Dataproc | Persistent application UI / Spark History Server link on the cluster page |
| After the app ended | **Spark History Server**, reading event logs (`spark.eventLog.enabled=true`, `spark.eventLog.dir`) |

## 2. The tabs
| Tab | Answers | Look at |
|---|---|---|
| **Jobs** | Which action ran, how long | One job per action; unexpected extra jobs (a stray `count()`, schema inference) |
| **Stages** | Where the time went | Duration, input, shuffle read/write, spill per stage |
| **Stage detail → Tasks** | Is the work evenly spread? | **Summary metrics** (min / 25th / median / 75th / max) and the event timeline |
| **Storage** | What's cached, how big, memory or disk | Fraction cached, size in memory vs on disk |
| **Environment** | Which configs are really set | `spark.sql.shuffle.partitions`, AQE, memory settings |
| **Executors** | Resources and failures | Memory used, GC time, failed tasks, shuffle per executor |
| **SQL / DataFrame** | The query plan with live metrics | Rows per operator, join type, "number of files read", spill per operator |

## 3. One query, stage by stage (real output)
The lab runs `orders ⋈ restaurants → groupBy(city) → sum, countDistinct` on 4 million orders:
```
stage 2   tasks    4 | input   27.2 KB | shuffle read       0 B write       0 B | task time min/med/max 0.32/0.32/0.32 s
stage 3   tasks    4 | input   25.7 MB | shuffle read       0 B write   33.2 MB | task time min/med/max 1.84/1.85/1.86 s
stage 4   tasks  200 | input       0 B | shuffle read   33.2 MB write   92.6 KB | task time min/med/max 0.01/0.03/0.18 s
stage 5   tasks  200 | input       0 B | shuffle read   92.6 KB write       0 B | task time min/med/max 0.00/0.00/0.02 s
executors tab: [('driver', 4, '434.4 MB')]
```
Read it like this:
- **Stage 2** reads the tiny restaurants table to broadcast it.
- **Stage 3** scans orders (25.7 MB read; the file is 40 MB but only 4 columns are needed), joins, partially aggregates, and writes **33.2 MB** of shuffle. All 4 tasks take ~1.8 s: balanced.
- **Stages 4–5** run **200 tasks** each for 33 MB and then 93 KB. Most tasks take 0.00–0.02 s: that's the `spark.sql.shuffle.partitions = 200` default being far too many for this data (lesson 03, and AQE fixes it, lesson 07).
- Two shuffles, because `countDistinct` needs an extra aggregation level (city+customer, then city).

## 4. The five numbers on a slow stage
1. **Duration and task count.** Thousands of tiny tasks = scheduling overhead. A handful of tasks for a lot of data = too little parallelism.
2. **Task time max vs median** (summary metrics). Max ≫ median (rule of thumb: > 3–5×) means **skew** or one slow node. Lab 05: median 0.09 s, max 1.64 s.
3. **Shuffle read/write.** Big shuffle = candidate for broadcast, earlier filter, or fewer columns.
4. **Spill (memory) / spill (disk).** Non-zero means tasks didn't fit in execution memory and wrote to disk (lesson 09). Lab 08: 65.9 MB spilled with 4 partitions, 0 with 64.
5. **GC time** (Executors tab or task metrics). > 10% of task time = memory pressure: too much per task, or caching too much.

And on the SQL tab: **rows out of each operator.** A join that outputs 10× its input rows is a duplicate-key explosion (Ch 9 lesson 04).

## 5. Reading the API yourself
The UI is backed by a REST API at `<ui>/api/v1/applications/<app-id>/…`:
```python
url = f"{sc.uiWebUrl}/api/v1/applications/{sc.applicationId}/stages?status=complete"
# per stage: numTasks, inputBytes, shuffleReadBytes, shuffleWriteBytes, memoryBytesSpilled, diskBytesSpilled ...
# /stages/<id>/<attempt>/taskSummary?quantiles=0.0,0.5,1.0  -> min/median/max per task metric
```
[project/common.py](project/common.py) `measure()` wraps this and prints one line per experiment. It's also how you'd build a regression check: fail CI if a job's shuffle doubles.

## Try it
1. Run lab 01 with `input()` before `spark.stop()`. Find stage 3 in the UI and compare its numbers with the printed line.
2. Open the SQL tab for the query. Which operator has the most output rows?
3. Set `spark.sql.shuffle.partitions` to 8 and rerun. How many tasks do stages 6–7 have now?

## Key takeaways
- Jobs → stages → tasks; the Stages tab and task summary metrics are where diagnosis happens.
- Check: task count, max vs median task time (skew), shuffle bytes, spill, GC.
- 200 tasks of 0.01 s each is a tuning smell.
- Everything in the UI is available from the REST API.

Next: [02: Reading physical plans](02-reading-physical-plans.md)
