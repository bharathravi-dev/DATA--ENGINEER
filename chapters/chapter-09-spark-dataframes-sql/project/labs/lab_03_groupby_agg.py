"""Lab for lesson 03: groupBy, agg, orderBy, and the aggregate functions you use daily."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab03")
orders, customers, restaurants = frames(spark)
o = orders.join(restaurants.select("restaurant_id", "city"), "restaurant_id")

print("== 1. Revenue per city (delivered only) ==")
(o.filter("status = 'DELIVERED'")
  .groupBy("city")
  .agg(F.count("*").alias("orders"),
       F.round(F.sum("total_amount"), 0).alias("revenue"),
       F.round(F.avg("total_amount"), 1).alias("avg_order"),
       F.min("total_amount").alias("min"), F.max("total_amount").alias("max"),
       F.countDistinct("customer_id").alias("customers"))
  .orderBy(F.desc("revenue"))
  .show())

print("== 2. Conditional aggregation: one row per city, a column per status ==")
(o.groupBy("city")
  .agg(F.sum(F.when(F.col("status") == "DELIVERED", 1).otherwise(0)).alias("delivered"),
       F.sum(F.when(F.col("status") == "CANCELLED", 1).otherwise(0)).alias("cancelled"),
       F.round(100 * F.avg((F.col("status") == "CANCELLED").cast("int")), 1).alias("cancel_pct"))
  .orderBy("city").show())

print("== 3. pivot: payment method per city ==")
o.groupBy("city").pivot("payment_method", ["UPI", "CARD", "CASH"]).count().orderBy("city").show()

print("== 4. count(*) vs count(col) vs countDistinct ==")
orders.agg(F.count("*").alias("count_star"), F.count("payment_method").alias("count_payment"),
           F.count("coupon").alias("count_coupon"), F.countDistinct("coupon").alias("distinct_coupons")).show()

print("== 5. approx_count_distinct vs countDistinct ==")
orders.agg(F.countDistinct("customer_id").alias("exact"), F.approx_count_distinct("customer_id").alias("approx")).show()
spark.stop()
