"""Shared bits for Chapter 11: big-ish FoodRun data built with spark.range, a local SparkSession with the UI on,
and helpers that read real metrics (stages, tasks, spill, shuffle) from Spark's monitoring REST API.

FoodRun is a MADE-UP food-delivery app. Data is generated deterministically from ids, so numbers repeat.
"""
import json
import os
import time
import urllib.request

PROJECT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(PROJECT, "work")


def get_spark(app_name="chapter11", cores=4, aqe=False, conf=None):
    from pyspark.sql import SparkSession
    b = (SparkSession.builder.appName(app_name).master("local[%d]" % cores)
         .config("spark.ui.enabled", "true")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.adaptive.enabled", str(aqe).lower())
         .config("spark.sql.shuffle.partitions", "200")          # Spark's default, on purpose
         .config("spark.sql.warehouse.dir", os.path.join(WORK, "spark-warehouse")))
    for k, v in (conf or {}).items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def orders_df(spark, n=4_000_000, skew=False):
    """n orders. restaurant_id in 1..1000 uniformly, or with skew=True, 60% of orders on restaurant 1."""
    from pyspark.sql import functions as F
    h = F.abs(F.xxhash64("order_id"))
    if skew:
        rid = F.when(h % 100 < 60, F.lit(1)).otherwise((h % 1000 + 1)).cast("int")
    else:
        rid = (h % 1000 + 1).cast("int")
    return (spark.range(n).withColumnRenamed("id", "order_id")
            .withColumn("restaurant_id", rid)
            .withColumn("customer_id", (F.abs(F.xxhash64("order_id", F.lit(7))) % 200_000 + 1).cast("int"))
            .withColumn("order_date", F.date_add(F.lit("2026-03-01").cast("date"), (F.col("order_id") % 28).cast("int")))
            .withColumn("status", F.when(F.col("order_id") % 12 == 0, "CANCELLED").otherwise("DELIVERED"))
            .withColumn("total_amount", (F.abs(F.xxhash64("order_id", F.lit(3))) % 900 + 80).cast("double")))


def restaurants_df(spark, n=1000):
    from pyspark.sql import functions as F
    cities = F.array(*[F.lit(c) for c in ["Bangalore", "Mumbai", "Hyderabad", "Chennai", "Pune", "Delhi"]])
    return (spark.range(1, n + 1).withColumnRenamed("id", "restaurant_id")
            .withColumn("restaurant_id", F.col("restaurant_id").cast("int"))
            .withColumn("city", cities[(F.col("restaurant_id") % 6).cast("int")])
            .withColumn("name", F.concat(F.lit("Restaurant "), F.col("restaurant_id").cast("string"))))


def ui_api(spark, path):
    sc = spark.sparkContext
    url = "%s/api/v1/applications/%s/%s" % (sc.uiWebUrl, sc.applicationId, path)
    with urllib.request.urlopen(url) as r:
        return json.loads(r.read())


def last_stage_id(spark):
    return max([s["stageId"] for s in ui_api(spark, "stages")], default=-1)


def stages_since(spark, since):
    out = []
    for s in sorted(ui_api(spark, "stages?status=complete"), key=lambda s: s["stageId"]):
        if s["stageId"] > since:
            out.append(s)
    return out


def task_quantiles(spark, stage):
    """min / median / max task duration (s) and shuffle read (bytes) for one stage."""
    q = ui_api(spark, "stages/%d/%d/taskSummary?quantiles=0.0,0.5,1.0" % (stage["stageId"], stage["attemptId"]))
    dur = q["executorRunTime"]
    sr = q.get("shuffleReadMetrics", {})
    rb = [a + b for a, b in zip(sr.get("localBytesRead", [0, 0, 0]), sr.get("remoteBytesRead", [0, 0, 0]))]
    return {"dur": [round(d / 1000, 2) for d in dur], "shuffle_read": rb}


def measure(spark, label, action):
    """Run action(); return seconds and a summary of the stages it created (tasks, shuffle, spill, skew)."""
    since = last_stage_id(spark)
    t0 = time.time()
    action()
    secs = time.time() - t0
    time.sleep(0.5)                            # let the listener finish updating the REST API
    st = stages_since(spark, since)
    res = {"label": label, "secs": round(secs, 2), "stages": len(st), "tasks": sum(s["numTasks"] for s in st),
           "shuffle_write": sum(s.get("shuffleWriteBytes", 0) for s in st),
           "spill_disk": sum(s.get("diskBytesSpilled", 0) for s in st),
           "spill_mem": sum(s.get("memoryBytesSpilled", 0) for s in st),
           "input": sum(s.get("inputBytes", 0) for s in st)}
    # the stage with the longest single task: where skew shows up
    worst = None
    for s in st:
        tq = task_quantiles(spark, s)
        if worst is None or tq["dur"][2] > worst[1]["dur"][2]:
            worst = (s, tq)
    if worst:
        res["max_task_s"] = worst[1]["dur"][2]
        res["median_task_s"] = worst[1]["dur"][1]
        res["worst_stage_tasks"] = worst[0]["numTasks"]
    return res


def human(n):
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024 or unit == "GB":
            return ("%d B" % n) if unit == "B" else "%.1f %s" % (n, unit)
        n /= 1024.0


def show(r):
    extra = ""
    if "max_task_s" in r:
        extra = " | slowest stage: %d tasks, median %.2fs, max %.2fs" % (r["worst_stage_tasks"], r["median_task_s"], r["max_task_s"])
    print("    %-34s %6.2fs | stages %2d | tasks %4d | input %9s | shuffle %9s | spill %9s%s" % (
        r["label"], r["secs"], r["stages"], r["tasks"], human(r["input"]), human(r["shuffle_write"]), human(r["spill_disk"]), extra))


def write_once(df, path, partition_by=None):
    if not os.path.exists(path):
        w = df.write.mode("overwrite")
        if partition_by:
            w = w.partitionBy(partition_by)
        w.parquet(path)
    return path
