"""Lab for lesson 10: column pruning, predicate pushdown, partition pruning, dynamic partition pruning."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import *  # noqa: F401,F403

spark = get_spark("lab10", conf={"spark.sql.shuffle.partitions": "16"})
opath = write_once(orders_df(spark), os.path.join(WORK, "orders"))
ppath = write_once(orders_df(spark), os.path.join(WORK, "orders_by_date"), partition_by="order_date")
spath = os.path.join(WORK, "orders_sorted")
if not os.path.exists(spath):
    orders_df(spark).orderBy("total_amount").write.parquet(spath)
o = spark.read.parquet(opath)

print("== 1. Column pruning: bytes read for 9 columns vs 2 ==")
show(measure(spark, "select * (all columns)", lambda: o.write.format("noop").mode("overwrite").save()))
show(measure(spark, "select order_id, total_amount", lambda: o.select("order_id", "total_amount").write.format("noop").mode("overwrite").save()))

print("\n== 2. Predicate pushdown: row groups skipped by min/max stats ==")
s = spark.read.parquet(spath)
show(measure(spark, "filter amount > 970, unsorted file", lambda: o.filter("total_amount > 970").write.format("noop").mode("overwrite").save()))
show(measure(spark, "filter amount > 970, sorted file", lambda: s.filter("total_amount > 970").write.format("noop").mode("overwrite").save()))
plan = s.filter("total_amount > 970")._jdf.queryExecution().executedPlan().toString()
print("    PushedFilters:", plan.split("PushedFilters: ")[1].split("]")[0] + "]")
print("    (pushdown happens in both; it only SAVES I/O when min/max stats let row groups be skipped: sorted data)")

print("\n== 3. Partition pruning: filter on the partition column ==")
p = spark.read.parquet(ppath)
show(measure(spark, "all 28 dates", lambda: p.agg(F.sum("total_amount")).collect()))
show(measure(spark, "order_date = '2026-03-03'", lambda: p.filter("order_date = '2026-03-03'").agg(F.sum("total_amount")).collect()))

print("\n== 4. Dynamic partition pruning: the filter is on the OTHER table ==")
cal = spark.createDataFrame([(f"2026-03-{d:02d}",) for d in range(1, 29)], "d STRING") \
           .selectExpr("CAST(d AS DATE) AS order_date", "dayofweek(CAST(d AS DATE)) IN (1, 7) AS is_weekend",
                       "CASE WHEN dayofweek(CAST(d AS DATE)) IN (1, 7) THEN 'weekend' ELSE 'weekday' END AS kind")
cpath = write_once(cal, os.path.join(WORK, "calendar_v2"))
cal = spark.read.parquet(cpath)
for cond in ["kind = 'weekend'", "is_weekend"]:
    q = lambda cond=cond: p.join(cal.filter(cond), "order_date").agg(F.sum("total_amount")).collect()  # noqa: E731
    for on in ["false", "true"]:
        spark.conf.set("spark.sql.optimizer.dynamicPartitionPruning.enabled", on)
        show(measure(spark, "filter %-17s DPP %s" % (cond, on), q))
    plan = p.join(cal.filter(cond), "order_date")._jdf.queryExecution().executedPlan().toString()
    print("    filter %s -> plan contains dynamicpruning: %s" % (cond, "dynamicpruning" in plan.lower()))
spark.stop()
