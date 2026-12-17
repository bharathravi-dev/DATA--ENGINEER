"""Runnable answers to the Chapter 10 exercises (11-exercises.md). Output: results/solutions.txt"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import WORK, events_path, get_spark, make_events

spark = get_spark("solutions")
ev = spark.read.json(events_path())
items = ev.select(F.col("order.order_id").alias("order_id"), F.col("order.restaurant.name").alias("restaurant"),
                  F.explode("order.items").alias("it"))


def ex(n, t):
    print("\n== Exercise %d: %s ==" % (n, t))


ex(1, "orders per city using dot notation")
ev.groupBy("order.customer.city").count().orderBy(F.desc("count")).show()

ex(2, "multi-line file of one object (not an array)")
p = os.path.join(WORK, "one.json")
json.dump(make_events(1)[0], open(p, "w"), indent=2)
print("    default  :", spark.read.json(p).columns)
print("    multiLine:", spark.read.option("multiLine", True).json(p).select("event_id", "order.order_id").collect())

ex(3, "orders with more than 2 items")
print("   ", ev.filter(F.size("order.items") > 2).count())

ex(4, "orders containing any 'Filter Coffee'")
print("   ", ev.filter(F.array_contains("order.items.name", "Filter Coffee")).count())

ex(5, "lowercase payment.method inside the struct with withField")
ev.select(F.col("order.payment").withField("method", F.lower("order.payment.method")).alias("p")).select("p.*").show(2)

ex(6, "count of each addon across all items")
items.select(F.explode("it.addons").alias("addon")).groupBy("addon").count().orderBy(F.desc("count")).show()

ex(7, "items with no addons, counted two ways")
print("    size(addons) = 0         :", items.filter(F.size("it.addons") == 0).count())
print("    explode_outer -> NULL col:", items.select(F.explode_outer("it.addons").alias("a")).filter("a IS NULL").count())

ex(8, "most common first item (line 1) per restaurant")
first = ev.select(F.col("order.restaurant.name").alias("restaurant"), F.col("order.items")[0]["name"].alias("first_item")) \
          .filter("first_item IS NOT NULL")
w = Window.partitionBy("restaurant").orderBy(F.desc("count"))
first.groupBy("restaurant", "first_item").count().withColumn("rk", F.row_number().over(w)).filter("rk = 1").orderBy("restaurant").show(truncate=False)

ex(9, "average basket value per platform (tags.platform) with aggregate()")
tot = F.aggregate("order.items", F.lit(0.0), lambda a, x: a + x["qty"] * x["price"])
ev.groupBy("tags.platform").agg(F.round(F.avg(tot), 1).alias("avg_basket"), F.count("*").alias("n")).orderBy("platform").show()

ex(10, "orders where every item is under 100 rupees (forall)")
print("   ", ev.filter(F.forall("order.items", lambda x: x["price"] < 100)).count())

ex(11, "apply a 10% discount to every price, keep the struct shape (transform + withField)")
d = ev.select("order.order_id", F.transform("order.items", lambda x: x.withField("price", F.round(x["price"] * 0.9, 2))).alias("items"))
d.select("order_id", "items.price").show(3)

ex(12, "get_json_object vs from_json on a JSON string column")
raw = spark.read.text(events_path())
print("    get_json_object qty type:", raw.select(F.get_json_object("value", "$.order.items[0].qty").alias("q")).dtypes)
print("    from_json qty type      :", raw.select(F.from_json("value", "order STRUCT<items: ARRAY<STRUCT<qty: INT>>>").alias("j"))
      .select(F.col("j.order.items")[0]["qty"].alias("q")).dtypes)

ex(13, "parse_json + variant_get vs from_json (row counts with experiment)")
v = raw.select(F.parse_json("value").alias("v"))
print("    experiment present (VARIANT):", v.filter(F.variant_get("v", "$.tags.experiment", "string").isNotNull()).count())

ex(14, "customer's distinct SKUs, sorted, and how many")
per = items.join(ev.select(F.col("order.order_id").alias("order_id"), F.col("order.customer.id").alias("cid")), "order_id") \
           .groupBy("cid").agg(F.array_sort(F.collect_set("it.sku")).alias("skus"))
per.select("cid", F.size("skus").alias("n"), F.slice("skus", 1, 3).alias("first3")).orderBy(F.desc("n"), "cid").show(3, truncate=False)

ex(15, "rebuild nested orders from flat rows, then to_json")
flat = items.select("order_id", "it.sku", "it.qty")
nested = flat.groupBy("order_id").agg(F.collect_list(F.struct("sku", "qty")).alias("items"))
nested.select(F.to_json(F.struct("order_id", "items")).alias("json")).orderBy("json").show(2, truncate=False)

ex(16, "map_filter / transform_values on tags")
m = ev.select(F.from_json(F.to_json("tags"), "MAP<STRING,STRING>").alias("t"))
m.select(F.map_filter("t", lambda k, v: k != "app_version").alias("no_version"),
         F.transform_values("t", lambda k, v: F.upper(v)).alias("upper")).show(2, truncate=False)

ex(17, "XML: menu items cheaper than 100")
xml = os.path.join(WORK, "xml", "menus.xml")
if os.path.exists(xml):
    x = spark.read.format("xml").option("rowTag", "item").load(xml)
    x.filter(F.col("price._VALUE") < 100).select("_sku", "name", "price._VALUE").show()
else:
    print("    run lab 03 first (it writes the XML file)")
spark.stop()
