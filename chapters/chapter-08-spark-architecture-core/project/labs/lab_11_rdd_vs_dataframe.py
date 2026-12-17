"""Lab for lesson 11: the same query with Python RDD lambdas and with a DataFrame.

Question: delivered revenue per city for 1,000,000 orders. Best of 3 runs each.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, get_spark, human, make_orders, ui_api

spark = get_spark("lab11")
sc = spark.sparkContext
rows = make_orders(1_000_000)
rdd = sc.parallelize(rows, 8).cache()
rdd.count()
df = spark.createDataFrame(rows, ORDER_DDL).repartition(8).cache()
df.count()


def best_of(fn, n=3):
    best, out = None, None
    for _ in range(n):
        t0 = time.time()
        out = fn()
        took = time.time() - t0
        best = took if best is None else min(best, took)
    return best, out


t_rdd, r1 = best_of(lambda: sorted(rdd.filter(lambda r: r[6] == "DELIVERED")
                                   .map(lambda r: (r[3], r[9])).reduceByKey(lambda a, b: a + b).collect()))
t_df, r2 = best_of(lambda: sorted((r[0], r[1]) for r in df.filter(F.col("status") == "DELIVERED")
                                  .groupBy("city").agg(F.sum("total_amount")).collect()))
print("== Delivered revenue per city, 1,000,000 orders ==")
print("    same answer? %s" % (r1 == r2))
for city, rev in r2:
    print("      %-10s %12d" % (city, rev))
print("    RDD + Python lambdas : %.2f s" % t_rdd)
print("    DataFrame            : %.2f s  (%.1fx faster)" % (t_df, t_rdd / t_df))
print("    cached in memory (Storage tab):")
for r in ui_api(spark, "storage/rdd"):
    print("      %-60s %s" % (r["name"][:60], human(r["memoryUsed"])))
spark.stop()
