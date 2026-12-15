"""Lab for lesson 05: what goes wrong with a folder of plain Parquet files, and what Delta fixes.

Prints:
  1. an overwrite job that crashes halfway: plain Parquet vs Delta
  2. UPDATE on plain Parquet vs on Delta
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, fresh_dir, get_spark, make_orders, short_error

spark = get_spark("lab05")
base = fresh_dir("lab05")
orders = spark.createDataFrame(make_orders(1000), ORDER_DDL)

# A "buggy" job: it works for most rows, then crashes on order 900.
# raise_error() is a built-in Spark SQL function that throws when it runs.
buggy = orders.withColumn(
    "total_amount",
    F.when(F.col("order_id") == 900, F.raise_error(F.lit("bug in row 900"))).otherwise(F.col("total_amount") * 2),
)

for fmt in ["parquet", "delta"]:
    path = os.path.join(base, fmt + "_orders")
    print("== 1. %s: write 1,000 good orders, then a crashing overwrite ==" % fmt.upper())
    orders.repartition(4).write.format(fmt).save(path)
    print("    rows before          :", spark.read.format(fmt).load(path).count())
    try:
        buggy.write.format(fmt).mode("overwrite").save(path)
    except Exception as e:  # noqa: BLE001
        print("    overwrite FAILED     :", short_error(e, 120))
    try:
        print("    rows after the crash :", spark.read.format(fmt).load(path).count())
    except Exception as e:  # noqa: BLE001
        print("    reading after crash  : ERROR", short_error(e, 120))
    on_disk = [f for f in os.listdir(path) if f.endswith(".parquet")]
    print("    parquet files on disk:", len(on_disk))
    if fmt == "delta":
        # inputFiles() = the files the CURRENT version of the log points to.
        live = spark.read.format("delta").load(path).inputFiles()
        print("    files the log uses   :", len(live), "(the rest are leftovers of the failed job)")
    print()

print("== 2. UPDATE orders SET status = 'REFUNDED' WHERE order_id = 1 ==")
pq_path = os.path.join(base, "parquet_orders_2")
orders.write.parquet(pq_path)
try:
    spark.sql("UPDATE parquet.`%s` SET status = 'REFUNDED' WHERE order_id = 1" % pq_path)
    print("    parquet: worked")
except Exception as e:  # noqa: BLE001
    print("    parquet: ERROR", short_error(e, 160))

delta_path = os.path.join(base, "delta_orders")
spark.sql("UPDATE delta.`%s` SET status = 'REFUNDED' WHERE order_id = 1" % delta_path)
row = spark.read.format("delta").load(delta_path).where("order_id = 1").select("order_id", "status").first()
print("    delta  : worked ->", row.asDict())

spark.stop()
