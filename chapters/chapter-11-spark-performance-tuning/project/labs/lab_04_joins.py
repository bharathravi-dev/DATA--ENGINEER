"""Lab for lesson 04: broadcast hash join vs sort-merge join vs shuffle hash join, measured."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

spark = get_spark("lab04", conf={"spark.sql.shuffle.partitions": "16"})
o = spark.read.parquet(write_once(orders_df(spark), os.path.join(WORK, "orders")))
r = spark.read.parquet(write_once(restaurants_df(spark), os.path.join(WORK, "restaurants")))
c = spark.range(1, 200_001).withColumnRenamed("id", "customer_id").withColumn("customer_id", F.col("customer_id").cast("int")) \
         .withColumn("segment", F.when(F.col("customer_id") % 10 == 0, "gold").otherwise("regular"))
cpath = write_once(c, os.path.join(WORK, "customers"))
c = spark.read.parquet(cpath)

def strategy(df):
    p = df._jdf.queryExecution().executedPlan().toString()
    return next((s for s in ["BroadcastHashJoin", "ShuffledHashJoin", "SortMergeJoin"] if s in p), "?")

print("== 1. 4M orders x 1,000 restaurants ==")
for label, df in [("default (auto broadcast)", o.join(r, "restaurant_id")),
                  ("hint merge (sort-merge)", o.join(r.hint("merge"), "restaurant_id")),
                  ("hint shuffle_hash", o.join(r.hint("shuffle_hash"), "restaurant_id"))]:
    res = measure(spark, "%s [%s]" % (label, strategy(df)), lambda df=df: df.groupBy("city").agg(F.sum("total_amount")).collect())
    show(res)

print("\n== 2. 4M orders x 200,000 customers (~1.5 MB on disk) ==")
for label, df in [("default", o.join(c, "customer_id")),
                  ("F.broadcast(customers)", o.join(F.broadcast(c), "customer_id")),
                  ("hint shuffle_hash", o.join(c.hint("shuffle_hash"), "customer_id"))]:
    show(measure(spark, "%s [%s]" % (label, strategy(df)), lambda df=df: df.groupBy("segment").agg(F.sum("total_amount")).collect()))

print("\n== 3. What decides auto-broadcast: size estimate vs threshold (10 MB default) ==")
for name, df in [("restaurants", r), ("customers", c), ("orders", o)]:
    est = int(str(df._jdf.queryExecution().optimizedPlan().stats().sizeInBytes()))
    print("    %-12s estimated %10s  -> %s" % (name, human(est), "broadcastable" if est < 10 * 1024 * 1024 else "too big"))
print("    note: the estimate is the IN-MEMORY size Spark predicts from file size and types, not the compressed file size")
spark.stop()
