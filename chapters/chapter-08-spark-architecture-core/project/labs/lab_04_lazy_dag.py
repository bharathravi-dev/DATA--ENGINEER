"""Lab for lesson 04: transformations are lazy, actions run jobs.

Prints:
  1. time spent building 5 transformations vs time spent in the action
  2. how many Spark jobs ran after the transformations (0) and after each action
  3. the plan Spark built before running anything
  4. the same DataFrame used by two actions = the work runs twice (unless cached)
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, get_spark, make_orders

spark = get_spark("lab04")
sc = spark.sparkContext
orders = spark.createDataFrame(make_orders(200_000), ORDER_DDL)


def jobs():
    return len(sc.statusTracker().getJobIdsForGroup())


base_jobs = jobs()
print("== 1. Build transformations ==")
t0 = time.time()
df = (orders
      .filter(F.col("status") == "DELIVERED")
      .withColumn("amount_with_tax", F.col("total_amount") * 1.05)
      .filter(F.col("city").isin("Mumbai", "Bangalore"))
      .groupBy("city").agg(F.round(F.sum("amount_with_tax"), 0).alias("revenue"))
      .orderBy("city"))
t_build = time.time() - t0
print("    5 transformations built in %.3f s; jobs run so far: %d" % (t_build, jobs() - base_jobs))

print()
print("== 2. Now an action ==")
t0 = time.time()
rows = df.collect()
print("    collect() took %.2f s; jobs run so far: %d" % (time.time() - t0, jobs() - base_jobs))
for r in rows:
    print("      %-10s %12.0f" % (r["city"], r["revenue"]))

print()
print("== 3. The plan Spark made (physical plan) ==")
df.explain()

print("== 4. Two actions on the same DataFrame ==")
before = jobs()
df.count()
df.count()
print("    two count() calls without cache -> %d new jobs (all the work, twice)" % (jobs() - before))
df.cache()
before = jobs()
df.count()   # fills the cache
df.count()   # served from the cache
print("    with cache()                    -> %d new jobs; 2nd count read cached data" % (jobs() - before))
print("    storage level:", df.storageLevel)
spark.stop()
