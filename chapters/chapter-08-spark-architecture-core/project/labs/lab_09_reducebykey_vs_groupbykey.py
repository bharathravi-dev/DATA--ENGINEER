"""Lab for lesson 09: reduceByKey vs groupByKey vs the DataFrame groupBy.

Same question three ways: total spend per customer for 1,000,000 orders (5,000 customers),
data in 8 partitions. Prints shuffle bytes and records written (Spark's monitoring API)
and the time, best of 2.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, get_spark, human, last_stage_id, make_orders, stage_summary

spark = get_spark("lab09", cores=4)
sc = spark.sparkContext
rows = make_orders(1_000_000)
pairs = sc.parallelize([(r[5], r[9]) for r in rows], 8).cache()   # (customer_id, total_amount)
pairs.count()
df = spark.createDataFrame(rows, ORDER_DDL).repartition(8).cache()
df.count()


def measure(name, action):
    best = None
    for _ in range(2):
        start = last_stage_id(spark)
        t0 = time.time()
        result = action()
        took = time.time() - t0
        stages = stage_summary(spark, start)
        best = took if best is None else min(best, took)
    w = sum(s["shuffle_write"] for s in stages)
    rec = sum(s["shuffle_records_written"] for s in stages)
    print("    %-34s shuffle write=%-9s records shuffled=%-9d time=%.2f s  customers=%d top=%s" % (
        name, human(w), rec, best, len(result), max(result, key=lambda kv: kv[1])))


print("== Total spend per customer: 1,000,000 orders, 5,000 customers, 8 partitions ==")
measure("groupByKey().mapValues(sum)", lambda: pairs.groupByKey().mapValues(sum).collect())
measure("reduceByKey(add)", lambda: pairs.reduceByKey(lambda a, b: a + b).collect())
measure("DataFrame groupBy().sum()",
        lambda: [(r[0], r[1]) for r in df.groupBy("customer_id").agg(F.sum("total_amount")).collect()])
spark.stop()
