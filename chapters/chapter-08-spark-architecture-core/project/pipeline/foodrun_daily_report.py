"""FoodRun daily report: a small Spark application you launch with spark-submit.

    spark-submit --master local[4] pipeline/foodrun_daily_report.py --orders 1000000 --api df
    spark-submit --master local[4] pipeline/foodrun_daily_report.py --orders 1000000 --api rdd

It answers three questions for one day of orders:
  1. delivered revenue and orders per city
  2. the top restaurant in each city
  3. how many "heavy" customers ordered 230+ times that day (the average is 200)
and then prints what Spark did: jobs, stages, tasks, shuffle bytes, time.
The same answers are computed with the DataFrame API (--api df) or RDDs (--api rdd).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import SparkSession
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import RESTAURANTS, WORK, human, ui_api

ap = argparse.ArgumentParser()
ap.add_argument("--input", default=os.path.join(WORK, "orders_1m.parquet"))
ap.add_argument("--api", choices=["df", "rdd"], default="df")
ap.add_argument("--out", default=os.path.join(WORK, "report"))
args = ap.parse_args()

# No .master() here on purpose: spark-submit decides where this runs.
spark = SparkSession.builder.appName("foodrun_daily_report_%s" % args.api).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
sc = spark.sparkContext
conf = sc.getConf()
print("    master=%s  deployMode=%s  driver.memory=%s  shuffle.partitions=%s  AQE=%s" % (
    sc.master, conf.get("spark.submit.deployMode", "client"), conf.get("spark.driver.memory", "(default 1g)"),
    spark.conf.get("spark.sql.shuffle.partitions"), spark.conf.get("spark.sql.adaptive.enabled")))

names = {k: v[0] for k, v in RESTAURANTS.items()}
t0 = time.time()

if args.api == "df":
    orders = spark.read.parquet(args.input)
    delivered = orders.filter(F.col("status") == "DELIVERED")
    city = delivered.groupBy("city").agg(F.count("*").alias("orders"), F.sum("total_amount").alias("revenue"))
    rest = (delivered.groupBy("city", "restaurant_id").agg(F.sum("total_amount").alias("revenue"))
            .withColumn("rn", F.row_number().over(Window.partitionBy("city").orderBy(F.col("revenue").desc())))
            .filter("rn = 1"))
    repeat = orders.groupBy("customer_id").count().filter("count >= 230").count()
    city_rows = sorted((r["city"], r["orders"], r["revenue"]) for r in city.collect())
    top_rows = sorted((r["city"], names[r["restaurant_id"]], r["revenue"]) for r in rest.collect())
    city.write.mode("overwrite").parquet(os.path.join(args.out, "city_revenue_df"))
else:
    # Same file, read as an RDD of Row objects: every row is turned into a Python object.
    orders = spark.read.parquet(args.input).rdd.map(tuple)
    delivered = orders.filter(lambda r: r[6] == "DELIVERED")
    city_rows = sorted((c, n, rev) for c, (n, rev) in
                       delivered.map(lambda r: (r[3], (1, r[9])))
                       .reduceByKey(lambda a, b: (a[0] + b[0], a[1] + b[1])).collect())
    by_rest = delivered.map(lambda r: ((r[3], r[4]), r[9])).reduceByKey(lambda a, b: a + b)
    top = by_rest.map(lambda kv: (kv[0][0], (kv[0][1], kv[1]))).reduceByKey(lambda a, b: a if a[1] >= b[1] else b)
    top_rows = sorted((c, names[rid], rev) for c, (rid, rev) in top.collect())
    repeat = orders.map(lambda r: (r[5], 1)).reduceByKey(lambda a, b: a + b).filter(lambda kv: kv[1] >= 230).count()
    spark.createDataFrame(city_rows, "city STRING, orders BIGINT, revenue BIGINT") \
        .write.mode("overwrite").parquet(os.path.join(args.out, "city_revenue_rdd"))
took = time.time() - t0

print("    city         delivered      revenue   top restaurant")
for (c, n, rev), (_, name, trev) in zip(city_rows, top_rows):
    print("    %-10s %10d %12d   %s (%d)" % (c, n, rev, name, trev))
print("    heavy customers (230+ orders): %d" % repeat)

jobs = ui_api(spark, "jobs")
stages = [s for s in ui_api(spark, "stages") if s["status"] == "COMPLETE"]
print("    jobs=%d  stages=%d  tasks=%d  shuffle write=%s  time=%.1f s" % (
    len(jobs), len(stages), sum(s["numTasks"] for s in stages),
    human(sum(s.get("shuffleWriteBytes", 0) for s in stages)), took))
spark.stop()
