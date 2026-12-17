"""Lab for lesson 06: NULL handling, then dates, times and time zones."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab06")
orders, customers, restaurants = frames(spark)

print("== 1. Where are the NULLs? ==")
orders.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in ["payment_method", "coupon", "total_amount"]]).show()
customers.select(F.sum(F.col("phone").isNull().cast("int")).alias("null_phones")).show()

print("== 2. fillna / dropna / coalesce ==")
print("    rows                         :", orders.count())
print("    dropna() (any column NULL)   :", orders.dropna().count())
print("    dropna(subset=payment_method):", orders.dropna(subset=["payment_method"]).count())
filled = orders.fillna({"payment_method": "UNKNOWN", "coupon": "NONE"})
print("    fillna -> payment mix        :", {r[0]: r[1] for r in filled.groupBy("payment_method").count().collect()})
orders.select("order_id", "coupon", F.coalesce("coupon", F.lit("NO_COUPON")).alias("coupon_or_default")).show(3)

print("== 3. NULL comparisons: = vs <=> vs isNull ==")
t = spark.createDataFrame([(1, None), (2, "UPI")], "id INT, pay STRING")
t.select("id", "pay", (F.col("pay") == "UPI").alias("eq_UPI"), (F.col("pay") != "UPI").alias("ne_UPI"),
         F.col("pay").eqNullSafe(F.lit(None)).alias("null_safe_eq_null"), F.col("pay").isNull().alias("isNull")).show()
print("    filter(pay != 'UPI') returns", t.filter(F.col("pay") != "UPI").count(), "rows (the NULL row is dropped!)")

print()
print("== 4. Dates and times ==")
d = orders.select("order_id", "order_ts").limit(3)
d.select("order_id", "order_ts",
         F.to_date("order_ts").alias("date"),
         F.date_format("order_ts", "EEE dd-MMM HH:mm").alias("pretty"),
         F.hour("order_ts").alias("hr"),
         F.dayofweek("order_ts").alias("dow"),
         F.date_trunc("hour", "order_ts").alias("hour_bucket"),
         F.from_utc_timestamp("order_ts", "Asia/Kolkata").alias("ist")).show(truncate=False)
print("    date maths:")
spark.sql("""SELECT date_add(DATE'2026-03-01', 30) AS plus30, datediff(DATE'2026-03-31', DATE'2026-03-01') AS days,
                    months_between(DATE'2026-06-01', DATE'2026-03-01') AS months, last_day(DATE'2026-02-10') AS eom,
                    to_date('15/03/2026', 'dd/MM/yyyy') AS parsed,
                    try_to_timestamp('not a date') AS bad_parse""").show()
print("    orders per weekday:")
(orders.groupBy(F.date_format("order_ts", "EEE").alias("weekday"), F.dayofweek("order_ts").alias("n"))
   .count().orderBy("n").show())
spark.stop()
