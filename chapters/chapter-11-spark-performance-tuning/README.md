# Chapter 11: Spark Performance Tuning ⭐⭐

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-11-spark-performance-tuning-) (Phase 2; mostly **not** in the course, so this chapter is self-study).
> Previous: [Chapter 10: Semi-Structured & Complex Data](../chapter-10-semi-structured-complex-data/README.md) · Next: [Chapter 12: Spark on Cloud, APIs & Integrations](../chapter-12-spark-cloud-apis-integrations/README.md)
>
> **Before you start:** Finish Ch 8 to Ch 10 (Ch 7 helps for file layout). Needs Python, PySpark and Java 17 or 21.

## Why this chapter matters
- **It's where experienced candidates win.** "How would you speed up this job?" and "tell me about a slow job you fixed" are asked in nearly every senior data engineering interview.
- **It saves real money.** On a cloud cluster, a 4× faster job is a 4× cheaper job.
- **Tuning is a method, not a list of configs.** Read the UI, find the slowest stage, name the cause (skew, shuffle, spill, too many/few partitions, wrong join, Python), change one thing, measure.

## How this chapter is organised
Every lab measures itself through the Spark UI's REST API (wall time, stages, tasks, input, shuffle, spill, min/median/max task time), so each lesson shows **real before/after numbers**. Labs ran with PySpark 4.0.5 in `local[4]` on 2026-12-15; outputs in [project/results/](project/results/). Data: 4 million generated FoodRun orders, optionally with 60% on one restaurant (skew).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-spark-ui-tour.md](01-spark-ui-tour.md) ⭐ | The UI tabs, stage metrics, the five numbers on a slow stage | lab 01 | 1 hr |
| [02-reading-physical-plans.md](02-reading-physical-plans.md) | `explain("formatted")` bottom-up, Exchange, codegen | lab 01 | 1 hr |
| [03-partitioning.md](03-partitioning.md) ⭐ | Input partitions, `repartition` vs `coalesce`, shuffle partitions, sizing | lab 03 | 1 hr |
| [04-join-tuning.md](04-join-tuning.md) | BHJ vs SMJ vs SHJ, size estimates, threshold, hints | lab 04 | 1 hr |
| [05-detecting-skew.md](05-detecting-skew.md) ⭐⭐ | Max vs median, key counts, what skew looks like | lab 05 | 45 min |
| [06-fixing-skew-salting-aqe.md](06-fixing-skew-salting-aqe.md) ⭐⭐ | Salting, AQE skew join, broadcast, measured | lab 05 | 1 hr |
| [07-adaptive-query-execution.md](07-adaptive-query-execution.md) ⭐ | Coalescing, runtime join switch, skew; the settings | lab 07 | 1 hr |
| [08-executor-memory-and-oom.md](08-executor-memory-and-oom.md) ⭐ | Memory layout, cores, overhead, OOM types and fixes | lab 08 | 1 hr |
| [09-cache-persist-spill.md](09-cache-persist-spill.md) | Storage levels, when caching helps, spill | lab 08 | 45 min |
| [10-pushdown-and-pruning.md](10-pushdown-and-pruning.md) | Column pruning, predicate pushdown, partition pruning, DPP | lab 10 | 1 hr |
| [11-other-optimizations.md](11-other-optimizations.md) | collect/count misuse, UDFs, small files, Photon, a tuning checklist | | 45 min |
| [12-mini-project-slow-to-fast.md](12-mini-project-slow-to-fast.md) ⭐⭐ | **Mini project:** a slow report with six mistakes, fixed: 15.84 s → 3.37 s, same output | project | 2 hrs |
| [13-exercises.md](13-exercises.md) | 22 exercises (diagnosis, code review, predictions) | | |
| [14-solutions.md](14-solutions.md) | Solutions, tied to lab numbers | | |
| [15-interview-questions.md](15-interview-questions.md) | 30 interview questions + rapid-fire scenarios | | |
| [16-practice-plan-and-checklist.md](16-practice-plan-and-checklist.md) | 5-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (Java 17 or 21; about 2 GB free RAM).
2. `./run_labs.sh` (all, ~3 min) or `./run_labs.sh 05`; `./run_local.sh` for the mini project.
3. Keep http://localhost:4040 open while a lab runs (add `input()` before `spark.stop()` to pause) and find each printed number in the UI.
4. Your times will differ from the recorded ones; compare **ratios** and **shuffle/spill bytes**, which are stable.
5. Local mode has one executor and no network, so shuffle is cheap here. On a cluster the gaps get bigger, not smaller.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 7: file sizes, Z-order, `OPTIMIZE`, data skipping | Ch 12: cluster sizing, Databricks job clusters, Photon |
| Ch 8: stages, shuffles, narrow vs wide, `reduceByKey` | Ch 14: tuning streaming (state size, trigger, partitions) |
| Ch 9: joins, UDF cost, `partitionBy` | Ch 22–23: system design and production scenario rounds |

## Key references
| Resource | Why |
|---|---|
| [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) | AQE, join hints, partition settings |
| [Spark tuning guide](https://spark.apache.org/docs/latest/tuning.html) | Memory management, serialization |
| [Spark monitoring and REST API](https://spark.apache.org/docs/latest/monitoring.html) | What the labs call to read metrics |
| [Spark configuration](https://spark.apache.org/docs/latest/configuration.html) | Every setting named in this chapter |
| [Databricks: Photon](https://docs.databricks.com/en/compute/photon.html) | Lesson 11 ⚠️ VERIFY URL |
