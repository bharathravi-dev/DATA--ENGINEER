"""Lab for lessons 01-02: what the Spark UI shows (read through its REST API) and how to read explain()."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

spark = get_spark("lab01")
print("Spark UI for this run:", spark.sparkContext.uiWebUrl, "(open it while the lab runs; add input() before spark.stop() to keep it)")
o = spark.read.parquet(write_once(orders_df(spark), os.path.join(WORK, "orders")))
r = spark.read.parquet(write_once(restaurants_df(spark), os.path.join(WORK, "restaurants")))
q = (o.filter("status = 'DELIVERED'").join(r, "restaurant_id")
      .groupBy("city").agg(F.round(F.sum("total_amount")).alias("revenue"), F.countDistinct("customer_id").alias("customers")))

print("\n== 1. Jobs and stages for one query (what the Jobs/Stages tabs show) ==")
since = last_stage_id(spark)
q.collect()
import time; time.sleep(0.5)
for s in stages_since(spark, since):
    tq = task_quantiles(spark, s)
    print("    stage %-3d tasks %4d | input %9s | shuffle read %9s write %9s | task time min/med/max %s s" % (
        s["stageId"], s["numTasks"], human(s.get("inputBytes", 0)), human(s.get("shuffleReadBytes", 0)),
        human(s.get("shuffleWriteBytes", 0)), "/".join("%.2f" % d for d in tq["dur"])))
ex = ui_api(spark, "executors")
print("    executors tab:", [(e["id"], e["totalCores"], human(e["maxMemory"])) for e in ex], "(local mode: one 'driver' executor)")

print("\n== 2. explain('formatted'): the physical plan, read bottom-up ==")
plan = q._jdf.queryExecution().explainString(spark._jvm.org.apache.spark.sql.execution.ExplainMode.fromString("simple"))
print("\n".join("    " + l for l in plan.splitlines()[:30]))

print("\n== 3. Things to look for in a plan ==")
p = plan
for k, why in [("PushedFilters", "filter pushed into the Parquet reader"), ("BroadcastHashJoin", "no shuffle for the big side"),
               ("SortMergeJoin", "both sides shuffled and sorted"), ("Exchange", "a shuffle boundary (new stage)"),
               ("HashAggregate", "aggregation (partial before shuffle, final after)"), ("ReadSchema", "columns actually read")]:
    print("    %-18s %-5s %s" % (k, "yes" if k in p else "no", why))
spark.stop()
