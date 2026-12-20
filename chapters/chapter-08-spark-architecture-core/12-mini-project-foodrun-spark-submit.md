# 12: Mini Project: The FoodRun Daily Report, Launched with spark-submit ⭐⭐

> A real Spark application, not a notebook: one Python file that reads a day of FoodRun orders from Parquet, answers three business questions, writes a result, and prints what Spark did underneath (jobs, stages, tasks, shuffle bytes, time). You launch it with `spark-submit` four times, changing one thing each time, and explain the differences using everything in this chapter.

## What you'll build
- `make_data.py`: 1,000,000 orders as an 8-file Parquet dataset
- `foodrun_daily_report.py`: a `spark-submit`-ready app with `argparse`, no hard-coded master, two implementations (`--api df` and `--api rdd`)
- `run_local.sh`: four launches, output saved to [results/run_output.txt](project/results/run_output.txt)

**Run it:** `cd project && ./run_local.sh` (about 1 minute; needs PySpark 4 and Java 17/21).

---

## 1. The app

```
project/
├── common.py                       FoodRun generator, local SparkSession, Spark REST API helpers
├── pipeline/
│   ├── make_data.py                1,000,000 orders → work/orders_1m.parquet
│   └── foodrun_daily_report.py     the application
└── run_local.sh                    spark-submit × 4
```

The three questions:
1. Delivered orders and revenue per city
2. The top restaurant (by delivered revenue) in each city
3. How many "heavy" customers ordered 230+ times that day (the average is 200)

Key parts of [foodrun_daily_report.py](project/pipeline/foodrun_daily_report.py):

```python
ap = argparse.ArgumentParser()
ap.add_argument("--input", default=os.path.join(WORK, "orders_1m.parquet"))
ap.add_argument("--api", choices=["df", "rdd"], default="df")
args = ap.parse_args()

# No .master() here on purpose: spark-submit decides where this runs.
spark = SparkSession.builder.appName("foodrun_daily_report_%s" % args.api).getOrCreate()
```

DataFrame version (question 2 uses a window function, Ch 9):
```python
rest = (delivered.groupBy("city", "restaurant_id").agg(F.sum("total_amount").alias("revenue"))
        .withColumn("rn", F.row_number().over(Window.partitionBy("city").orderBy(F.col("revenue").desc())))
        .filter("rn = 1"))
```
RDD version of the same question:
```python
by_rest = delivered.map(lambda r: ((r[3], r[4]), r[9])).reduceByKey(lambda a, b: a + b)
top = by_rest.map(lambda kv: (kv[0][0], (kv[0][1], kv[1]))).reduceByKey(lambda a, b: a if a[1] >= b[1] else b)
```

How it launches ([run_local.sh](project/run_local.sh)):
```bash
spark-submit --master "local[4]" --driver-memory 2g \
  --conf spark.sql.shuffle.partitions=8 --conf spark.sql.adaptive.enabled=false \
  pipeline/foodrun_daily_report.py --api df
```

---

## 2. The results

```
== 0. make the input once: 1,000,000 orders as Parquet ==
    wrote work/orders_1m.parquet: 8 files, 14.1 MB

== 1. DataFrame API, shuffle.partitions=8 ==
    master=local[4]  deployMode=client  driver.memory=2g  shuffle.partitions=8  AQE=false
    city         delivered      revenue   top restaurant
    Bangalore      352295    119900820   Punjab Dhaba (65879529)
    Chennai        105613     22697114   Chennai Tiffins (22697114)
    Hyderabad      176635    101647351   Biryani Junction (101647351)
    Mumbai         245944    146641104   Slice Street (110629688)
    heavy customers (230+ orders): 102
    jobs=5  stages=11  tasks=58  shuffle write=169.6 KB  time=5.2 s

== 2. RDD API (Python lambdas) ==
    ... same answers ...
    jobs=5  stages=9  tasks=33  shuffle write=95.9 KB  time=13.5 s

== 3. DataFrame API, shuffle.partitions=200 (the default) ==
    ... same answers ...
    jobs=5  stages=11  tasks=1018  shuffle write=306.2 KB  time=9.8 s

== 4. DataFrame API, shuffle.partitions=200 but AQE on ==
    ... same answers ...
    jobs=11  stages=11  tasks=23  shuffle write=294.9 KB  time=5.6 s
```

All four runs give identical answers. Only the work underneath changes.

| Run | What changed | Tasks | Time | Why |
|---|---|---|---|---|
| 1 | Baseline: DataFrame, 8 shuffle partitions | 58 | **5.2 s** | Catalyst + Tungsten; column pruning means only 4 columns are read |
| 2 | RDD with Python lambdas | 33 | **13.5 s** (2.6× slower) | Every one of 1,000,000 rows becomes a Python object (`.rdd.map(tuple)`), and every lambda runs in a Python worker. Fewer tasks and less shuffle, yet slower: the cost is CPU and serialisation, not the shuffle |
| 3 | DataFrame with the default 200 shuffle partitions | **1,018** | **9.8 s** (1.9× slower) | Each of the 5 shuffles now has 200 reduce tasks, mostly processing a handful of rows. Task scheduling overhead dominates. Shuffle bytes almost double from per-partition overhead |
| 4 | 200 partitions, but **AQE** on | **23** | **5.6 s** | AQE looked at the real shuffle sizes and **coalesced** 200 tiny partitions into a few. It recovered run 1's speed without hand-tuning. (More jobs, because AQE runs each stage as its own job to re-plan in between) |

Lessons from this table, in interview language:
- **"The shuffle isn't always the bottleneck."** Run 2 shuffled the least and was the slowest; Python serialisation cost more.
- **"200 shuffle partitions is a default, not a rule."** For small data it creates thousands of near-empty tasks. Either size it (rule of thumb: ~100–200 MB per shuffle partition, Ch 11) or let AQE coalesce.
- **"AQE is on by default since Spark 3.2 for a reason."** The labs turned it off only to keep plans readable.

---

## 3. Explore it in the Spark UI

Add `input("Press Enter to finish")` just before `spark.stop()` in the app, run one launch, and open http://localhost:4040:

| Tab | What to look for |
|---|---|
| **Jobs** | 5 jobs in run 1: one per action (`collect` × 2, `count`, the write), plus one for the window's sort. Click one to see its stages |
| **Stages** | Task counts (4 or 8 vs 200), shuffle read/write per stage, task time distribution |
| **SQL / DataFrame** | The plan as boxes; `Exchange` boxes are shuffles; the scan shows "number of files read" and "size of files read" |
| **Executors** | One executor called `driver` with 4 cores (local mode, lesson 02) |
| **Environment** | Every config value, including the ones set with `--conf` |

---

## 4. Extend it (do at least two)

1. **Broadcast the restaurant names.** Load restaurants as a 6-row DataFrame and join with `F.broadcast(...)` instead of the Python dict. Find `BroadcastHashJoin` in the SQL tab.
2. **Cache wisely.** `delivered` is used by two questions. Add `.cache()` in the DataFrame version. Does the time drop? How many jobs now?
3. **Cluster mode on Kubernetes (paper exercise).** Write the `spark-submit` command for a K8s cluster with 4 executors × 2 cores × 4 GB, the input on S3, and the app in a container image. Which flags change, and which file paths must change?
4. **Scale the input.** Change `make_data.py` to 5,000,000 orders. Which run's time grows fastest?
5. **Write results properly.** Write the city table to `--out` as Parquet partitioned by `city`, and print the folder layout.

---

## What to put in your portfolio
The four-run table above with your own numbers, the `spark-submit` command, and two sentences each on why runs 2 and 3 were slower and how AQE fixed run 3.

---

**Next:** [13: Practice Exercises](13-exercises.md)
