"""Lab for lessons 07-08: window functions, and three ways to de-duplicate."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab08")
orders, customers, restaurants = frames(spark)
o = orders.filter("status = 'DELIVERED'").withColumn("order_date", F.to_date("order_ts"))

print("== 1. Ranking: top 2 orders per restaurant by amount ==")
w = Window.partitionBy("restaurant_id").orderBy(F.desc("total_amount"), "order_id")
(o.withColumn("row_number", F.row_number().over(w))
  .withColumn("rank", F.rank().over(w))
  .withColumn("dense_rank", F.dense_rank().over(w))
  .filter("row_number <= 2")
  .select("restaurant_id", "order_id", "total_amount", "row_number", "rank", "dense_rank")
  .orderBy("restaurant_id", "row_number").show())

print("== 2. rank vs dense_rank vs row_number on ties ==")
t = spark.createDataFrame([("a", 900.0), ("b", 900.0), ("c", 700.0)], "id STRING, amt DOUBLE")
wt = Window.orderBy(F.desc("amt"))
t.select("id", "amt", F.row_number().over(wt).alias("row_number"), F.rank().over(wt).alias("rank"),
         F.dense_rank().over(wt).alias("dense_rank")).show()

print("== 3. lag / lead: hours between one customer's orders ==")
wc = Window.partitionBy("customer_id").orderBy("order_ts")
(o.filter("customer_id = 42")
  .withColumn("prev_ts", F.lag("order_ts").over(wc))
  .withColumn("hours_since_prev", F.round((F.col("order_ts").cast("long") - F.col("prev_ts").cast("long")) / 3600, 1))
  .withColumn("next_amount", F.lead("total_amount").over(wc))
  .select("order_id", "order_ts", "total_amount", "hours_since_prev", "next_amount").show(6))

print("== 4. Running total and 3-day moving average of daily revenue (Mumbai) ==")
daily = (o.join(restaurants, "restaurant_id").filter("city = 'Mumbai'")
          .groupBy("order_date").agg(F.round(F.sum("total_amount"), 0).alias("revenue")))
wd = Window.orderBy("order_date")
(daily.withColumn("running_total", F.sum("revenue").over(wd.rowsBetween(Window.unboundedPreceding, Window.currentRow)))
      .withColumn("moving_avg_3d", F.round(F.avg("revenue").over(wd.rowsBetween(-2, 0)), 0))
      .withColumn("pct_of_week", F.round(100 * F.col("revenue") / F.sum("revenue").over(Window.partitionBy()), 1))
      .orderBy("order_date").show())

print("== 5. De-duplication ==")
dupes = orders.union(orders.filter("order_id <= 300").withColumn("total_amount", F.col("total_amount") + 1))
print("    rows with dupes                   :", dupes.count())
print("    distinct()                        :", dupes.distinct().count(), " (rows differ in amount, so dupes stay)")
print("    dropDuplicates(['order_id'])      :", dupes.dropDuplicates(["order_id"]).count(), " (keeps an ARBITRARY copy)")
latest = (dupes.withColumn("rn", F.row_number().over(Window.partitionBy("order_id").orderBy(F.desc("total_amount"))))
               .filter("rn = 1").drop("rn"))
print("    row_number() keep highest amount  :", latest.count(), "| order 1 amount:",
      latest.filter("order_id = 1").first()["total_amount"], "vs original",
      orders.filter("order_id = 1").first()["total_amount"])
spark.stop()
