"""Lab for lesson 08: higher-order functions transform, filter, exists, aggregate (no explode, no UDF)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

import time  # noqa: E402

spark = get_spark("lab08")
ev = spark.read.json(events_path())
items = F.col("order.items")

print("== 1. transform / filter / exists / forall / aggregate ==")
out = ev.select(
    "order.order_id",
    F.transform(items, lambda x: x["qty"] * x["price"]).alias("line_totals"),
    F.filter(items, lambda x: x["price"] >= 250)["sku"].alias("premium_skus"),
    F.exists(items, lambda x: F.size(x["addons"]) > 0).alias("any_addon"),
    F.forall(items, lambda x: x["qty"] == 1).alias("all_single"),
    F.aggregate(items, F.lit(0.0), lambda acc, x: acc + x["qty"] * x["price"]).alias("basket_total"))
out.show(5, truncate=False)

print("== 2. Same in SQL lambda syntax ==")
ev.createOrReplaceTempView("ev")
spark.sql("""SELECT `order`.order_id,
                    aggregate(`order`.items, 0D, (acc, x) -> acc + x.qty * x.price) AS basket_total,
                    transform(`order`.items, x -> upper(x.name)) AS names
             FROM ev LIMIT 3""").show(truncate=False)

print("== 3. Basket total: HOF vs explode+groupBy vs Python UDF (best of 3) ==")
from pyspark.sql.types import DoubleType  # noqa: E402
big = ev.select("order.order_id", "order.items")
for _ in range(5):                          # 5,000 x 32 = 160,000 orders
    big = big.unionByName(big)
big = big.cache(); big.count()

@F.udf(DoubleType())
def total_udf(its):
    return float(sum(i["qty"] * i["price"] for i in its))

def best(f):
    t = []
    for _ in range(3):
        t0 = time.time(); f(); t.append(time.time() - t0)
    return min(t)

cases = {
    "aggregate() HOF": lambda: big.select(F.sum(F.aggregate("items", F.lit(0.0), lambda a, x: a + x["qty"] * x["price"]))).collect(),
    "explode + groupBy": lambda: big.select("order_id", F.explode("items").alias("x"))
                                   .groupBy("order_id").agg(F.sum(F.col("x.qty") * F.col("x.price")).alias("t"))
                                   .agg(F.sum("t")).collect(),
    "Python UDF": lambda: big.select(F.sum(total_udf("items"))).collect(),
}
print("    orders:", big.count())
for k, f in cases.items():
    print("    %-18s %.2f s" % (k, best(f)))
print("    (explode+groupBy multiplies rows and shuffles; the HOF stays inside each row, no shuffle)")

print()
print("== 4. Other array functions worth knowing ==")
spark.sql("""SELECT array_distinct(array(1,2,2,3)) AS d, array_union(array(1,2), array(2,3)) AS u,
                    array_intersect(array(1,2), array(2,3)) AS i, array_except(array(1,2), array(2)) AS e,
                    flatten(array(array(1), array(2,3))) AS f, slice(array(1,2,3,4), 2, 2) AS s,
                    array_join(array('a','b'), '|') AS j, sequence(1, 5) AS seq""").show(truncate=False)
spark.stop()
