"""Lab for lesson 09: collect_list, collect_set, and rebuilding nested data (array_agg, struct)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

spark = get_spark("lab09")
ev = spark.read.json(events_path())
lines = ev.select("order.order_id", "order.customer.id", F.explode("order.items").alias("it")) \
          .select("order_id", F.col("id").alias("customer_id"), "it.sku", "it.qty", "it.price")

print("== 1. collect_list keeps duplicates and (no guaranteed) order; collect_set dedups ==")
per_cust = lines.groupBy("customer_id").agg(F.collect_list("sku").alias("all_skus"), F.collect_set("sku").alias("distinct_skus"))
per_cust.select("customer_id", F.size("all_skus").alias("n_list"), F.size("distinct_skus").alias("n_set"),
                F.slice(F.array_sort("distinct_skus"), 1, 4).alias("first_4_sorted")).orderBy("customer_id").show(3, truncate=False)

print("== 2. Ordered list: sort an array of structs, or collect after a window ==")
ordered = (lines.groupBy("order_id")
           .agg(F.array_sort(F.collect_list(F.struct(F.col("price").alias("p"), "sku")), lambda l, r: F.when(l["p"] > r["p"], -1).when(l["p"] < r["p"], 1).otherwise(0)).alias("by_price")))
ordered.filter(F.size("by_price") == 3).orderBy("order_id").show(3, truncate=False)

print("== 3. Rebuild nested data (the reverse of explode) ==")
rebuilt = lines.groupBy("order_id", "customer_id").agg(
    F.collect_list(F.struct("sku", "qty", "price")).alias("items"),
    F.round(F.sum(F.col("qty") * F.col("price")), 2).alias("total"))
rebuilt.printSchema()
print("    rows:", rebuilt.count(), "(back to one per order)")

print("== 4. The memory trap ==")
sizes = per_cust.select(F.size("all_skus").alias("n"))
print("    largest list per customer:", sizes.agg(F.max("n")).first()[0], "elements; fine here.")
print("    collect_list on a key with 50 million rows builds a 50-million-element array in ONE task -> OOM.")
spark.stop()
