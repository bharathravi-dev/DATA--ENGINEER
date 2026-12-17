"""Lab for lessons 04-05: every join type on tiny tables, join strategies, union vs unionByName."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab04")
left = spark.createDataFrame([(1, "Asha"), (2, "Ravi"), (3, "Meena")], "customer_id INT, name STRING")
right = spark.createDataFrame([(1, 101), (1, 102), (3, 103), (4, 104)], "customer_id INT, order_id INT")

print("== 1. Join types: customers (1,2,3) vs orders for customers (1,1,3,4) ==")
for how in ["inner", "left", "right", "full", "left_semi", "left_anti", "cross"]:
    j = left.join(right, "customer_id", how) if how != "cross" else left.crossJoin(right.withColumnRenamed("customer_id", "o_customer_id"))
    rows = [tuple(r) for r in j.orderBy(*j.columns).collect()]
    print("    %-10s %2d rows  %s" % (how, len(rows), rows if len(rows) <= 6 else str(rows[:6])[:-1] + ", ...]"))

print()
print("== 2. Duplicate column names after a join on an expression ==")
j = left.join(right, left.customer_id == right.customer_id, "inner")
print("    columns:", j.columns)
try:
    j.select("customer_id").show()
except Exception as e:  # noqa: BLE001
    print("    select('customer_id') ->", short_error(e, 120))
print("    fix 1: join on the column NAME  ->", left.join(right, "customer_id").columns)
print("    fix 2: aliases                 ->", left.alias("c").join(right.alias("o"), F.col("c.customer_id") == F.col("o.customer_id"))
      .select("c.customer_id", "name", "order_id").columns)

print()
print("== 3. Join strategies: what Spark picks ==")
orders, customers, restaurants = frames(spark)
def strategy(df):
    plan = df._jdf.queryExecution().executedPlan().toString()
    for name in ["BroadcastHashJoin", "SortMergeJoin", "ShuffledHashJoin", "BroadcastNestedLoopJoin", "CartesianProduct"]:
        if name in plan:
            return name
def size_estimate(df):
    return f"{int(str(df._jdf.queryExecution().optimizedPlan().stats().sizeInBytes())):,}"
print("    orders x restaurants (6 rows, built in Python):", strategy(orders.join(restaurants, "restaurant_id")))
print("        why? Spark's size estimate for restaurants =", size_estimate(restaurants), "bytes (unknown -> huge)")
rest_path = os.path.join(WORK, "lab04_restaurants")
restaurants.write.mode("overwrite").parquet(rest_path)
rest_pq = spark.read.parquet(rest_path)
print("    orders x restaurants read from Parquet         :", strategy(orders.join(rest_pq, "restaurant_id")))
print("        size estimate now =", size_estimate(rest_pq), "bytes (< 10 MB threshold -> broadcast)")
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
print("    Parquet table, auto-broadcast OFF              :", strategy(orders.join(rest_pq, "restaurant_id")))
print("    with F.broadcast() hint                        :", strategy(orders.join(F.broadcast(restaurants), "restaurant_id")))
print("    with .hint('shuffle_hash')                     :", strategy(orders.join(restaurants.hint("shuffle_hash"), "restaurant_id")))
bands = spark.createDataFrame([("small", 0.0, 300.0), ("medium", 300.0, 700.0), ("large", 700.0, 1e9)],
                              "band STRING, lo DOUBLE, hi DOUBLE")
cond = (orders.total_amount >= bands.lo) & (orders.total_amount < bands.hi)
print("    non-equi join (amount between lo and hi)       :", strategy(orders.join(F.broadcast(bands), cond)))
print("    non-equi join, no hint, broadcast OFF          :", strategy(orders.join(bands, cond)))
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", str(10 * 1024 * 1024))

print()
print("== 4. union vs unionByName ==")
a = spark.createDataFrame([(1, "UPI")], "order_id INT, payment STRING")
b = spark.createDataFrame([("CARD", 2)], "payment STRING, order_id INT")
try:
    print("    union (by position)      :", [tuple(r) for r in a.union(b).collect()])
except Exception as e:  # noqa: BLE001
    print("    union (by position)      :", short_error(e, 110))
print("    unionByName              :", [tuple(r) for r in a.unionByName(b).collect()])
c = spark.createDataFrame([(3, "CASH", "WELCOME50")], "order_id INT, payment STRING, coupon STRING")
print("    unionByName(allowMissingColumns=True):", [tuple(r) for r in a.unionByName(c, allowMissingColumns=True).collect()])
print("    union keeps duplicates   :", a.union(a).count(), "rows; .distinct() ->", a.union(a).distinct().count())
spark.stop()
