"""Chapter 11 mini project: the same FoodRun daily report, written slow (baseline) and tuned.

Two outputs from the same joined data:
  1. revenue per city per day (with GST)          -> output/<version>/city_daily
  2. top 10 restaurants by delivered revenue       -> output/<version>/top_restaurants

Baseline mistakes (all common in real code reviews):
  B1 restaurants built from a Python list -> no size stats -> sort-merge join on SKEWED data (60% one restaurant)
  B2 a Python UDF for GST
  B3 AQE off and 200 shuffle partitions on small data
  B4 reads every column, filters late
  B5 the joined DataFrame is recomputed for each output (no cache) and count() is called for "logging"
  B6 coalesce(1) before writing the city report
Tuned fixes: broadcast join, built-in expression, AQE on, select + filter early, cache once, no coalesce(1).

Run:  python pipeline/daily_report.py            (runs both and prints a before/after table)
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import WORK, get_spark, human, measure, orders_df, write_once

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
CITIES = ["Bangalore", "Mumbai", "Hyderabad", "Chennai", "Pune", "Delhi"]


def restaurants_python_list(spark):
    rows = [(i, CITIES[i % 6], "Restaurant %d" % i) for i in range(1, 1001)]
    return spark.createDataFrame(rows, "restaurant_id INT, city STRING, name STRING")


def baseline(spark, orders_path):
    spark.conf.set("spark.sql.adaptive.enabled", "false")
    spark.conf.set("spark.sql.shuffle.partitions", "200")
    gst = F.udf(lambda x: round(x * 1.05, 2) if x is not None else None, "double")          # B2
    o = spark.read.parquet(orders_path)                                                      # B4: all columns
    r = restaurants_python_list(spark)                                                       # B1
    j = o.join(r, "restaurant_id").withColumn("amount_gst", gst("total_amount"))
    print("      [baseline] joined rows:", j.count())                                          # B5: extra job
    delivered = j.filter("status = 'DELIVERED'")                                             # B4: late filter
    city = delivered.groupBy("order_date", "city").agg(F.round(F.sum("amount_gst"), 2).alias("revenue"))
    city.coalesce(1).write.mode("overwrite").parquet(os.path.join(OUT, "baseline", "city_daily"))     # B6
    top = (delivered.groupBy("restaurant_id", "name").agg(F.round(F.sum("amount_gst"), 2).alias("revenue"))
           .orderBy(F.desc("revenue")).limit(10))                                            # B5: recomputes the join
    top.write.mode("overwrite").parquet(os.path.join(OUT, "baseline", "top_restaurants"))


def tuned(spark, orders_path):
    spark.conf.set("spark.sql.adaptive.enabled", "true")                                     # B3
    spark.conf.set("spark.sql.shuffle.partitions", "200")                                    # AQE coalesces
    o = (spark.read.parquet(orders_path)
         .filter("status = 'DELIVERED'")                                                     # B4
         .select("restaurant_id", "order_date", "total_amount"))
    r = restaurants_python_list(spark)
    j = (o.join(F.broadcast(r), "restaurant_id")                                             # B1
          .withColumn("amount_gst", F.round(F.col("total_amount") * 1.05, 2))                # B2
          .cache())                                                                          # B5
    city = j.groupBy("order_date", "city").agg(F.round(F.sum("amount_gst"), 2).alias("revenue"))
    city.write.mode("overwrite").parquet(os.path.join(OUT, "tuned", "city_daily"))           # B6
    top = (j.groupBy("restaurant_id", "name").agg(F.round(F.sum("amount_gst"), 2).alias("revenue"))
           .orderBy(F.desc("revenue")).limit(10))
    top.write.mode("overwrite").parquet(os.path.join(OUT, "tuned", "top_restaurants"))
    j.unpersist()


def main():
    spark = get_spark("ch11-mini-project", conf={"spark.sql.autoBroadcastJoinThreshold": "10m"})
    orders_path = write_once(orders_df(spark, skew=True), os.path.join(WORK, "orders_skewed"))
    spark.read.parquet(orders_path).count()                         # warm up the JVM and file cache once
    results = []
    for name, fn in [("baseline", baseline), ("tuned", tuned), ("baseline", baseline), ("tuned", tuned)]:
        print("    running", name)
        results.append(measure(spark, name, lambda fn=fn: fn(spark, orders_path)))
    best = {}
    for r in results:                                               # best of 2 per version
        if r["label"] not in best or r["secs"] < best[r["label"]]["secs"]:
            best[r["label"]] = r
    b, t = best["baseline"], best["tuned"]
    print("\n    %-28s %12s %12s" % ("metric (best of 2 runs)", "baseline", "tuned"))
    for k, f in [("wall time", lambda r: "%.2f s" % r["secs"]), ("stages", lambda r: str(r["stages"])),
                 ("tasks", lambda r: str(r["tasks"])), ("input read", lambda r: human(r["input"])),
                 ("shuffle written", lambda r: human(r["shuffle_write"])), ("spill to disk", lambda r: human(r["spill_disk"])),
                 ("slowest single task", lambda r: "%.2f s" % r.get("max_task_s", 0))]:
        print("    %-28s %12s %12s" % (k, f(b), f(t)))
    print("    speed-up: %.1fx" % (b["secs"] / t["secs"]))

    rb = spark.read.parquet(os.path.join(OUT, "baseline", "city_daily"))
    rt = spark.read.parquet(os.path.join(OUT, "tuned", "city_daily"))
    same = rb.exceptAll(rt).count() == 0 and rt.exceptAll(rb).count() == 0
    print("    same city_daily rows from both versions:", same, "(%d rows)" % rt.count())
    tb = [tuple(x) for x in spark.read.parquet(os.path.join(OUT, "baseline", "top_restaurants")).orderBy(F.desc("revenue")).collect()]
    tt = [tuple(x) for x in spark.read.parquet(os.path.join(OUT, "tuned", "top_restaurants")).orderBy(F.desc("revenue")).collect()]
    print("    same top 10 restaurants:", tb == tt, "| #1:", tt[0])
    spark.stop()


if __name__ == "__main__":
    main()
