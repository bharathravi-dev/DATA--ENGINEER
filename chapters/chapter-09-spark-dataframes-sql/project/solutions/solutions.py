"""Runnable answers to the Chapter 9 exercises (16-exercises.md). Output: results/solutions.txt

Run: python solutions/solutions.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import WORK, frames, get_spark, short_error

spark = get_spark("solutions")
orders, customers, restaurants = frames(spark)
o = orders.join(F.broadcast(restaurants.select("restaurant_id", "city", F.col("name").alias("restaurant"))), "restaurant_id")


def ex(n, title):
    print("\n== Exercise %d: %s ==" % (n, title))


ex(1, "customers schema with non-nullable id")
from pyspark.sql.types import DateType, IntegerType, StringType, StructField, StructType  # noqa: E402
sch = StructType([StructField("customer_id", IntegerType(), False), StructField("name", StringType()),
                  StructField("city", StringType()), StructField("signup_date", DateType()), StructField("phone", StringType())])
c2 = spark.createDataFrame(customers.rdd, sch)
print("   ", c2.schema.simpleString(), "| customer_id nullable:", c2.schema["customer_id"].nullable)

ex(2, "peak-hour orders (12-14 or 19-21)")
h = F.hour("order_ts")
print("    peak orders:", orders.filter(h.between(12, 14) | h.between(19, 21)).count())

ex(3, "average items per order by status, sorted")
orders.groupBy("status").agg(F.round(F.avg("items"), 2).alias("avg_items"), F.count("*").alias("n")).orderBy("status").show()

ex(4, "revenue and orders per city and payment method")
(o.filter("status = 'DELIVERED'").groupBy("city", "payment_method")
  .agg(F.count("*").alias("orders"), F.round(F.sum("total_amount")).alias("revenue"))
  .orderBy("city", F.desc("revenue")).show(8))

ex(5, "coupon usage % per restaurant")
(o.groupBy("restaurant").agg(F.round(100 * F.avg(F.col("coupon").isNotNull().cast("int")), 1).alias("coupon_pct"))
  .orderBy(F.desc("coupon_pct")).show())

ex(6, "customers who never ordered (anti join)")
print("    never ordered:", customers.join(orders, "customer_id", "left_anti").count(),
      "| customers who ordered:", orders.select("customer_id").distinct().count())

ex(7, "left join orders -> customers keeps 10,000 rows")
print("    rows after left join:", orders.join(customers, "customer_id", "left").count(), "(customer_id is unique in customers)")

ex(8, "join row explosion: join on city instead of id")
bad = orders.join(restaurants.select("restaurant_id", "city"), "restaurant_id").join(customers.select("city", "customer_id").withColumnRenamed("customer_id", "cid"), "city")
print("    rows when joining orders to customers on CITY:", f"{bad.count():,}")

ex(9, "unionByName with a missing column")
a = orders.select("order_id", "status").limit(2)
b = orders.select("order_id").limit(1)
print("   ", [tuple(r) for r in a.unionByName(b, allowMissingColumns=True).collect()])

ex(10, "non-UPI orders with and without NULL payments")
print("    != 'UPI'               :", orders.filter(F.col("payment_method") != "UPI").count())
print("    != 'UPI' or NULL        :", orders.filter(~F.col("payment_method").eqNullSafe("UPI")).count())

ex(11, "orders per IST date vs UTC date")
ist = orders.withColumn("d_utc", F.to_date("order_ts")).withColumn("d_ist", F.to_date(F.from_utc_timestamp("order_ts", "Asia/Kolkata")))
(ist.groupBy("d_utc").count().withColumnRenamed("count", "utc")
    .join(ist.groupBy("d_ist").count().withColumnRenamed("count", "ist"), F.col("d_utc") == F.col("d_ist"), "full")
    .orderBy(F.coalesce("d_utc", "d_ist")).show())

ex(12, "top 3 customers by revenue per city, ties share rank")
cust_rev = o.filter("status='DELIVERED'").groupBy("city", "customer_id").agg(F.sum("total_amount").alias("rev"))
w = Window.partitionBy("city").orderBy(F.desc("rev"))
cust_rev.withColumn("rk", F.rank().over(w)).filter("rk <= 3").orderBy("city", "rk").show(12)

ex(13, "median gap in hours between a customer's orders")
wc = Window.partitionBy("customer_id").orderBy("order_ts")
gaps = orders.withColumn("gap_h", (F.col("order_ts").cast("long") - F.lag("order_ts").over(wc).cast("long")) / 3600)
print("    median gap (hours):", round(gaps.agg(F.percentile_approx("gap_h", 0.5)).first()[0], 1))

ex(14, "day-over-day revenue change % per city")
daily = o.filter("status='DELIVERED'").withColumn("d", F.to_date("order_ts")).groupBy("city", "d").agg(F.sum("total_amount").alias("rev"))
wd = Window.partitionBy("city").orderBy("d")
(daily.withColumn("dod_pct", F.round(100 * (F.col("rev") / F.lag("rev").over(wd) - 1), 1))
      .filter("city = 'Chennai'").orderBy("d").show())

ex(15, "restaurant share of its city's revenue")
rr = o.filter("status='DELIVERED'").groupBy("city", "restaurant").agg(F.sum("total_amount").alias("rev"))
rr.withColumn("share_pct", F.round(100 * F.col("rev") / F.sum("rev").over(Window.partitionBy("city")), 1)).orderBy("city", F.desc("share_pct")).show()

ex(16, "dropDuplicates is not deterministic; row_number is")
dupes = orders.filter("order_id <= 300").withColumn("total_amount", F.col("total_amount") + 1).unionByName(orders)
picks = set()
for n in [7, 3, 11]:
    picks.add(dupes.repartition(n).dropDuplicates(["order_id"]).filter("order_id = 1").first()["total_amount"])
print("    amounts kept for order 1 across 3 partitionings with dropDuplicates:", sorted(picks))

ex(17, "SQL version of top-2 orders per restaurant")
orders.createOrReplaceTempView("orders")
spark.sql("""SELECT restaurant_id, order_id, total_amount FROM (
               SELECT *, row_number() OVER (PARTITION BY restaurant_id ORDER BY total_amount DESC, order_id) AS rn
               FROM orders WHERE status = 'DELIVERED') WHERE rn <= 2 ORDER BY restaurant_id, rn""").show(4)

ex(18, "parameterized SQL function")
def orders_above(amount):
    return spark.sql("SELECT count(*) AS n FROM orders WHERE total_amount > :amt", args={"amt": amount})
print("    orders above 1000:", orders_above(1000).first()["n"])

ex(19, "partitionBy after repartition(200) vs repartition(col)")
import glob, shutil  # noqa: E401,E402
od = orders.withColumn("order_date", F.to_date("order_ts"))
for label, d in [("repartition(200)", od.repartition(200)), ("repartition('order_date')", od.repartition("order_date"))]:
    p = os.path.join(WORK, "sol19")
    shutil.rmtree(p, ignore_errors=True)
    d.write.partitionBy("order_date").parquet(p)
    print("    %-26s -> %d files" % (label, len(glob.glob(os.path.join(p, "*", "*.parquet")))))

ex(20, "PERMISSIVE without _corrupt_record")
p = os.path.join(WORK, "sol20.csv")
open(p, "w").write("order_id,total_amount\n1,250.0\n2,abc\n")
print("   ", [tuple(r) for r in spark.read.option("header", True).schema("order_id INT, total_amount DOUBLE").csv(p).collect()],
      "<- row 2 looks like a real NULL amount")

ex(21, "quoted comma in CSV")
open(p, "w").write('order_id,total_amount,status\n6,"1,200.0",DELIVERED\n')
print("    default:", [tuple(r) for r in spark.read.option("header", True).csv(p).collect()])

ex(22, "phone mask with built-ins (no UDF)")
customers.select("phone", F.regexp_replace("phone", r"\d(?=\d{4})", "X").alias("masked")).filter("phone IS NOT NULL").show(2)

ex(23, "filter on a UDF blocks pushdown")
pq = os.path.join(WORK, "sol23")
orders.write.mode("overwrite").parquet(pq)
up = F.udf(lambda s: s.upper() if s else None, "string")
for label, cond in [("built-in", F.upper("status") == "DELIVERED"), ("plain column", F.col("status") == "DELIVERED"), ("udf", up("status") == "DELIVERED")]:
    plan = spark.read.parquet(pq).filter(cond)._jdf.queryExecution().executedPlan().toString()
    print("    %-12s PushedFilters: %s" % (label, plan.split("PushedFilters: ")[1].split("]")[0] + "]"))

ex(24, "ANSI off: bad cast becomes NULL")
spark.conf.set("spark.sql.ansi.enabled", "false")
print("   ", spark.sql("SELECT cast('abc' AS DOUBLE) AS v").first()["v"])
spark.conf.set("spark.sql.ansi.enabled", "true")

ex(25, "count(*) vs count(col) vs avg with NULL amounts")
t = spark.createDataFrame([(1, 100.0), (2, None), (3, 200.0)], "id INT, amt DOUBLE")
t.agg(F.count("*").alias("rows"), F.count("amt").alias("non_null"), F.avg("amt").alias("avg"),
      F.avg(F.coalesce("amt", F.lit(0.0))).alias("avg_null_as_0")).show()
spark.stop()
