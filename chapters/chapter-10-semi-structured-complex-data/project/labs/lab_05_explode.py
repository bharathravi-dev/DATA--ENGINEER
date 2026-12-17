"""Lab for lesson 05: explode, explode_outer, posexplode, inline: one row per array element."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

spark = get_spark("lab05")
ev = spark.read.json(events_path())

print("== 1. explode: one row per item ==")
items = ev.select("order.order_id", F.explode("order.items").alias("item"))
print("    orders:", ev.count(), "| item rows:", items.count())
items.select("order_id", "item.sku", "item.qty", "item.price").show(5)

print("== 2. explode drops rows whose array is empty or NULL; explode_outer keeps them ==")
addons = ev.select("order.order_id", F.explode("order.items").alias("it")).select("order_id", "it.sku", "it.addons")
print("    item rows                     :", addons.count())
print("    item rows with no addons      :", addons.filter(F.size("addons") == 0).count())
print("    explode(addons)       -> rows :", addons.select("order_id", "sku", F.explode("addons")).count())
print("    explode_outer(addons) -> rows :", addons.select("order_id", "sku", F.explode_outer("addons")).count())

print()
print("== 3. posexplode: keep the position (line number in the basket) ==")
ev.select("order.order_id", F.posexplode("order.items").alias("line_no", "it")) \
  .select("order_id", "line_no", "it.sku").filter("order_id <= 2").show()

print("== 4. inline: explode an array of structs straight into columns ==")
ev.select("order.order_id", F.inline("order.items")).show(3)

print("== 5. Two explodes = a cross product (the classic bug) ==")
two = (ev.select("order.order_id", "order.items", F.map_keys(F.from_json(F.to_json("tags"), "MAP<STRING,STRING>")).alias("k"))
         .select("order_id", F.explode("items").alias("it"), "k").select("order_id", "it", F.explode("k").alias("tag")))
print("    rows after exploding items AND tag keys:", two.count(), "(items x tags per order)")

print()
print("== 6. Revenue per SKU from nested data ==")
(items.groupBy("item.sku", "item.name")
      .agg(F.sum("item.qty").alias("qty"), F.round(F.sum(F.col("item.qty") * F.col("item.price"))).alias("revenue"))
      .orderBy(F.desc("revenue")).show(5))
spark.stop()
