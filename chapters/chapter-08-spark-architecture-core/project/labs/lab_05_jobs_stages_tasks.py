"""Lab for lesson 05: jobs -> stages -> tasks, and where the shuffle happens.

Prints, for three queries on 400,000 orders split into 4 partitions:
  1. narrow only (filter + withColumn)       -> 1 stage, no shuffle
  2. one wide step (groupBy city)             -> 2 stages, a small shuffle
  3. two wide steps (join + groupBy)          -> more stages, bigger shuffle
For each: stages, tasks per stage, shuffle bytes (from Spark's monitoring API),
and the Exchange operators in the physical plan.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, RESTAURANTS, get_spark, human, last_stage_id, make_orders, stage_summary

spark = get_spark("lab05", conf={"spark.sql.autoBroadcastJoinThreshold": "-1"})  # force a shuffle join for the demo
orders = spark.createDataFrame(make_orders(400_000), ORDER_DDL).repartition(4).cache()
orders.count()  # materialise the cache so the queries below start from 4 in-memory partitions
restaurants = spark.createDataFrame([(k, v[0]) for k, v in RESTAURANTS.items()], "restaurant_id INT, name STRING")
print("orders partitions:", orders.rdd.getNumPartitions(), "| spark.sql.shuffle.partitions:",
      spark.conf.get("spark.sql.shuffle.partitions"))


def run(title, df):
    print()
    print("== %s ==" % title)
    plan = df._jdf.queryExecution().executedPlan().toString()
    exchanges = [l.strip() for l in plan.splitlines() if "Exchange" in l]
    print("    Exchange operators in plan: %d" % len(exchanges))
    for e in exchanges:
        print("      " + e[:110])
    start = last_stage_id(spark)
    df.write.format("noop").mode("overwrite").save()   # runs the whole query, writes nothing
    for s in stage_summary(spark, start):
        print("    stage %-3d tasks=%-3d shuffle write=%-9s shuffle read=%-9s records shuffled=%d" % (
            s["stage"], s["tasks"], human(s["shuffle_write"]), human(s["shuffle_read"]),
            s["shuffle_records_written"]))


run("1. narrow only: filter + withColumn",
    orders.filter("status = 'DELIVERED'").withColumn("with_tax", F.col("total_amount") * 1.05))
run("2. one wide step: groupBy(city)",
    orders.groupBy("city").agg(F.sum("total_amount").alias("revenue")))
run("3. two wide steps: join restaurants, then groupBy(name)",
    orders.join(restaurants, "restaurant_id").groupBy("name").agg(F.sum("total_amount").alias("revenue")))
spark.stop()
