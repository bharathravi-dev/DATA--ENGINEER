"""Lab for lesson 07: Adaptive Query Execution: coalescing partitions, switching joins at runtime."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

spark = get_spark("lab07")
o = spark.read.parquet(write_once(orders_df(spark), os.path.join(WORK, "orders")))
r = spark.read.parquet(write_once(restaurants_df(spark), os.path.join(WORK, "restaurants")))
c = spark.read.parquet(write_once(spark.range(1, 200_001).withColumnRenamed("id", "customer_id")
                                  .withColumn("customer_id", F.col("customer_id").cast("int"))
                                  .withColumn("segment", F.when(F.col("customer_id") % 10 == 0, "gold").otherwise("regular")),
                                  os.path.join(WORK, "customers")))

print("== 1. Coalescing shuffle partitions ==")
q1 = lambda: o.groupBy("restaurant_id").agg(F.sum("total_amount")).collect()  # noqa: E731
show(measure(spark, "AQE off, 200 partitions", q1))
spark.conf.set("spark.sql.adaptive.enabled", "true")
show(measure(spark, "AQE on", q1))

print("\n== 2. Switching sort-merge -> broadcast at runtime ==")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "300k")
print("    customers estimated at", human(int(str(c._jdf.queryExecution().optimizedPlan().stats().sizeInBytes()))),
      "> 300 KB threshold, and Spark (no column stats) assumes a filter keeps the same size")
for aqe in ["false", "true"]:
    spark.conf.set("spark.sql.adaptive.enabled", aqe)
    df = o.join(c.filter("customer_id % 1000 = 0"), "customer_id")   # 200 rows after the filter.groupBy("segment").agg(F.sum("total_amount"))
    static = df._jdf.queryExecution().executedPlan().toString()
    res = measure(spark, "AQE %s" % aqe, lambda df=df: df.collect())
    final = df._jdf.queryExecution().executedPlan().toString()
    show(res)
    print("        plan before run: %s | after run: %s" % (
        "SortMergeJoin" if "SortMergeJoin" in static else "BroadcastHashJoin",
        ("BroadcastHashJoin" if "BroadcastHashJoin" in final else "SortMergeJoin") + (" (isFinalPlan=true)" if "isFinalPlan=true" in final else "")))
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "10m")

print("\n== 3. Key AQE settings and their values here ==")
for k in ["spark.sql.adaptive.enabled", "spark.sql.adaptive.coalescePartitions.enabled",
          "spark.sql.adaptive.advisoryPartitionSizeInBytes", "spark.sql.adaptive.skewJoin.enabled",
          "spark.sql.adaptive.skewJoin.skewedPartitionFactor", "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes",
          "spark.sql.adaptive.autoBroadcastJoinThreshold"]:
    try:
        print("    %-58s %s" % (k, spark.conf.get(k)))
    except Exception:  # noqa: BLE001
        print("    %-58s (unset: falls back to the non-adaptive setting)" % k)
spark.stop()
