"""Lab for lesson 04: StructType, ArrayType, MapType: create, access, modify."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

spark = get_spark("lab04")
ev = spark.read.json(events_path())

print("== 1. Struct: dot access, getField, select struct.*, build with struct() ==")
ev.select("order.restaurant.*").distinct().orderBy("id").show()
ev.select(F.struct(F.col("order.order_id").alias("id"), F.col("order.payment.method").alias("pay")).alias("s")).show(2)

print("== 2. Changing a field inside a struct: withField / dropFields ==")
ch = ev.select(F.col("order.payment").withField("method", F.lower("order.payment.method")).dropFields("coupon").alias("payment"))
ch.printSchema()
ch.show(2)

print("== 3. Array: size, index, element_at, array_contains, sort_array ==")
ev.select("event_id",
          F.size("order.items").alias("n"),
          F.col("order.items")[0]["sku"].alias("first_sku"),
          F.element_at("order.items", -1)["sku"].alias("last_sku"),
          F.array_contains("order.items.sku", "PZ-COKE").alias("has_coke"),
          F.sort_array("order.items.price", asc=False).alias("prices_desc")).show(4, truncate=False)
print("    order.items.sku on an array of structs returns an ARRAY of skus:", ev.select("order.items.sku").dtypes)
print("    distinct basket sizes:", sorted(r[0] for r in ev.select(F.size("order.items")).distinct().collect()))
try:
    ev.select(F.col("order.items")[5]).first()
    print("    items[5] on a short array -> NULL (no error)")
except Exception as e:  # noqa: BLE001
    print("    items[5] on a short array ->", short_error(e, 100))
print("    try_element_at(items, 6) ->", ev.select(F.try_element_at("order.items", F.lit(6))).first()[0])

print()
print("== 4. Map: keys, values, lookup, explode a map ==")
tags_map = F.from_json(F.to_json("tags"), "MAP<STRING,STRING>")
m = ev.select("event_id", tags_map.alias("tags"))
m.select("event_id", F.map_keys("tags").alias("keys"), F.col("tags")["platform"].alias("platform"),
         F.col("tags").getItem("experiment").alias("experiment")).show(4, truncate=False)
m.select(F.explode("tags")).groupBy("key").count().orderBy("key").show()
print("    experiment counts:", {r[0]: r[1] for r in m.groupBy(F.col("tags")["experiment"]).count().collect()})

print("== 5. Building arrays and maps ==")
spark.sql("""SELECT array(1, 2, 3) AS a, map('UPI', 58, 'CARD', 25) AS m,
                    named_struct('lat', 19.07, 'lon', 72.87) AS geo,
                    map_from_arrays(array('a','b'), array(1, 2)) AS m2,
                    arrays_zip(array('x','y'), array(10, 20)) AS z""").show(truncate=False)
spark.stop()
