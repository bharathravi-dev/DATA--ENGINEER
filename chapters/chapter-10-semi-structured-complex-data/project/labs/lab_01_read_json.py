"""Lab for lessons 01-02: reading nested JSON Lines and multi-line JSON; inferred vs explicit schema."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import WORK, events_path, get_spark, make_events, short_error

spark = get_spark("lab01")
path = events_path()

print("== 1. JSON Lines (one object per line): inferred schema ==")
df = spark.read.json(path)
df.printSchema()
print("    rows:", df.count())

print("== 2. Dot notation reaches into structs ==")
df.select("event_id", "order.order_id", "order.customer.city", "order.customer.address.geo.lat",
          F.size("order.items").alias("n_items"), "tags").show(3, truncate=False)

print("== 3. Multi-line JSON (a pretty-printed array) ==")
ml = os.path.join(WORK, "multiline.json")
with open(ml, "w") as f:
    json.dump(make_events(3), f, indent=2)
print("    without multiLine: columns =", spark.read.json(ml).columns, "(every line is a broken record)")
print("    with multiLine   :", spark.read.option("multiLine", True).json(ml).count(), "rows")

print()
print("== 4. Inferred vs explicit schema ==")
DDL = """event_id STRING, event_type STRING, event_ts TIMESTAMP,
  `order` STRUCT<order_id: BIGINT,
                 customer: STRUCT<id: INT, city: STRING, address: STRUCT<pin: STRING, geo: STRUCT<lat: DOUBLE, lon: DOUBLE>>>,
                 restaurant: STRUCT<id: INT, name: STRING>,
                 items: ARRAY<STRUCT<sku: STRING, name: STRING, qty: INT, price: DOUBLE, addons: ARRAY<STRING>>>,
                 payment: STRUCT<method: STRING, coupon: STRING>>,
  tags MAP<STRING, STRING>"""
def timed(f):
    t = time.time(); r = f(); return r, time.time() - t
(_, t_inf) = timed(lambda: spark.read.json(path).count())
(_, t_exp) = timed(lambda: spark.read.schema(DDL).json(path).count())
print("    inferred : %.2fs  event_ts type = %s, tags type = %s" % (t_inf, dict(df.dtypes)["event_ts"], dict(df.dtypes)["tags"][:40]))
dx = spark.read.schema(DDL).json(path)
print("    explicit : %.2fs  event_ts type = %s, tags type = %s" % (t_exp, dict(dx.dtypes)["event_ts"], dict(dx.dtypes)["tags"]))
print("    inference made 'tags' a STRUCT with a field per key seen:", df.select("tags.*").columns)

print()
print("== 5. Schema drift: a new field appears in tomorrow's file ==")
drift = os.path.join(WORK, "drift.jsonl")
e = make_events(2)
e[1]["order"]["delivery_fee"] = 30.0
with open(drift, "w") as f:
    f.write("\n".join(json.dumps(x) for x in e))
print("    inferred : delivery_fee in schema?", "delivery_fee" in spark.read.json(drift).select("order.*").columns)
print("    explicit : delivery_fee in schema?", "delivery_fee" in spark.read.schema(DDL).json(drift).select("order.*").columns,
      "(silently ignored)")
spark.stop()
