"""Lab for lessons 10-11: save modes, partitionBy, bucketBy, dynamic partition overwrite."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

import glob
import shutil

spark = get_spark("lab11")
orders, customers, restaurants = frames(spark)
o = orders.withColumn("order_date", F.to_date("order_ts"))
base = os.path.join(WORK, "lab11")
shutil.rmtree(base, ignore_errors=True)

def n_rows(path):
    return spark.read.parquet(path).count()

print("== 1. Save modes ==")
p = os.path.join(base, "orders_parquet")
o.limit(100).write.mode("errorifexists").parquet(p)
print("    errorifexists (first write) : rows", n_rows(p))
try:
    o.limit(100).write.mode("errorifexists").parquet(p)
except Exception as e:  # noqa: BLE001
    print("    errorifexists (again)       :", short_error(e, 90))
o.limit(100).write.mode("ignore").parquet(p)
print("    ignore                      : rows", n_rows(p), "(silently did nothing)")
o.limit(50).write.mode("append").parquet(p)
print("    append                      : rows", n_rows(p))
o.limit(10).write.mode("overwrite").parquet(p)
print("    overwrite                   : rows", n_rows(p))

print()
print("== 2. partitionBy(order_date) ==")
pp = os.path.join(base, "by_date")
o.write.mode("overwrite").partitionBy("order_date").parquet(pp)
folders = sorted(os.path.basename(f) for f in glob.glob(os.path.join(pp, "order_date=*")))
print("    folders:", folders)
print("    files per folder:", len(glob.glob(os.path.join(pp, folders[0], "*.parquet"))),
      "(one per writing task that had rows for that date)")
plan = spark.read.parquet(pp).filter("order_date = '2026-03-03'")._jdf.queryExecution().executedPlan().toString()
print("    PartitionFilters:", plan.split("PartitionFilters: ")[1].split("]")[0] + "]")

print()
print("== 3. Static vs dynamic partition overwrite ==")
fix = o.filter("order_date = '2026-03-03'").withColumn("total_amount", F.col("total_amount") * 0 + 1.0)
fix.write.mode("overwrite").partitionBy("order_date").parquet(pp)
print("    static (default) overwrite of one day -> folders left:",
      len(glob.glob(os.path.join(pp, "order_date=*"))), "(the other 6 days are GONE)")
o.write.mode("overwrite").partitionBy("order_date").parquet(pp)
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
fix.write.mode("overwrite").partitionBy("order_date").parquet(pp)
print("    dynamic overwrite of one day          -> folders left:", len(glob.glob(os.path.join(pp, "order_date=*"))),
      "| 3 March revenue now:", spark.read.parquet(pp).filter("order_date='2026-03-03'").agg(F.sum("total_amount")).first()[0])
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "static")

print()
print("== 4. bucketBy: pre-shuffled tables for joins ==")
spark.sql("DROP TABLE IF EXISTS orders_b"); spark.sql("DROP TABLE IF EXISTS customers_b")
o.write.bucketBy(8, "customer_id").sortBy("customer_id").mode("overwrite").saveAsTable("orders_b")
customers.write.bucketBy(8, "customer_id").sortBy("customer_id").mode("overwrite").saveAsTable("customers_b")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
j = spark.table("orders_b").join(spark.table("customers_b"), "customer_id")
plan = j._jdf.queryExecution().executedPlan().toString()
print("    bucketed join  : Exchange operators =", plan.count("Exchange"), "| SortMergeJoin:", "SortMergeJoin" in plan)
j2 = o.join(customers, "customer_id")
print("    unbucketed join: Exchange operators =", j2._jdf.queryExecution().executedPlan().toString().count("Exchange"))

print()
print("== 5. Writer options worth knowing ==")
c = os.path.join(base, "csv_out")
o.limit(3).write.mode("overwrite").option("header", True).option("compression", "gzip").csv(c)
print("    csv files:", sorted(os.path.basename(f) for f in glob.glob(os.path.join(c, "*.csv.gz"))))
o.coalesce(1).write.mode("overwrite").option("maxRecordsPerFile", 4000).parquet(os.path.join(base, "capped"))
print("    maxRecordsPerFile=4000 on 10,000 rows ->", len(glob.glob(os.path.join(base, "capped", "*.parquet"))), "files")
spark.stop()
