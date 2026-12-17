# 12: Mini Project: Tune a Slow FoodRun Report (Before/After Numbers) ⭐⭐

> The roadmap's interview prep says: have a story like "a job took 2 hours, I found skew in the Spark UI, applied a broadcast join and the job dropped to 15 minutes". This project gives you a real one, measured: the same report written with six common mistakes, then fixed, with Spark's own metrics before and after and a check that both produce identical results.

**Code:** [project/pipeline/daily_report.py](project/pipeline/daily_report.py) · output in [project/results/mini_project.txt](project/results/mini_project.txt) · run with `./run_local.sh`

---

## 1. The job
From 4 million orders (60% on one restaurant, lesson 05), produce:
1. Delivered revenue (incl. 5% GST) per city per day.
2. Top 10 restaurants by delivered revenue.

## 2. The baseline's mistakes
| # | Mistake | Why it's slow |
|---|---|---|
| B1 | Restaurants built with `createDataFrame` from a Python list | No size stats → sort-merge join instead of broadcast, on **skewed** data |
| B2 | Python UDF for GST | Rows serialized to Python workers |
| B3 | AQE off, 200 shuffle partitions | Hundreds of empty tasks; no runtime fixes |
| B4 | Reads every column; filters `DELIVERED` after the join | More bytes into the shuffle |
| B5 | Joined data recomputed for each output; a "logging" `count()` | Three full joins instead of one |
| B6 | `coalesce(1)` before writing | The last stage runs on one core |

The tuned version fixes each: `F.broadcast`, a built-in expression, AQE on, `filter` + `select` before the join, `cache()` the joined data once, no `coalesce(1)`.

## 3. Results (best of 2 runs each, local[4])
```
metric (best of 2 runs)          baseline        tuned
wall time                         15.84 s       3.37 s
stages                                 13            7
tasks                                 628           19
input read                        22.2 MB     177.1 MB
shuffle written                   47.3 MB     123.2 KB
spill to disk                     25.0 MB          0 B
slowest single task                5.58 s       1.94 s
speed-up: 4.7x
same city_daily rows from both versions: True (168 rows)
same top 10 restaurants: True | #1: (1, 'Restaurant 1', 1223078670.45)
```
How to read it:
- **4.7× faster**, same results (checked with `exceptAll` both ways).
- **Shuffle 47 MB → 123 KB**: the broadcast join removed the orders shuffle entirely; what's left is the small aggregations.
- **Spill 25 MB → 0** and **slowest task 5.6 s → 1.9 s**: the skewed sort-merge partition (60% of orders in one task) is gone.
- **628 → 19 tasks**: AQE coalescing plus fewer stages (no extra count, no recomputation).
- **Input read went *up*** (22 → 177 MB). That's the cache: the tuned job reads the cached joined data for each output, and the REST API counts cached reads as input. It's memory, not disk, which is why it's still much faster. A good reminder to read metrics with context instead of trusting one number.

## 4. Your interview story (fill in with this or your own job)
> "We had a daily revenue report on ~4M orders a day that took 16 minutes on a small cluster *(scale the numbers to your case)*. In the Spark UI one task in the join stage ran for most of the stage and spilled to disk; a key count showed 60% of orders belonged to one restaurant chain. The plan showed a sort-merge join because the restaurants table was built in code and had no statistics. I broadcast the dimension, replaced a Python UDF with a built-in, moved the status filter before the join, cached the joined data that fed two outputs instead of recomputing it, removed a logging count and a `coalesce(1)`, and turned on AQE. Shuffle dropped from 47 MB to 123 KB, spill to zero, and runtime fell 4.7×, with outputs verified identical."

Say what you measured, what you changed, and how you verified correctness. Interviewers probe the "how did you know" part.

## 5. Make it yours
1. Apply one fix at a time and record the time after each. Which fix gave the most? (Expect: broadcast.)
2. Remove the skew (`orders_df(skew=False)`) and rerun. How much of the gain was skew-specific?
3. Replace `cache()` with writing the joined data to Parquet and reading it back. Compare.
4. Run on Databricks with and without Photon ⚠️ NOT RUN here.

Next: [13: Exercises](13-exercises.md)
