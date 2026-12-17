"""Lab for lesson 07: from_json, to_json, get_json_object, schema_of_json, and the VARIANT type (Spark 4.0)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

spark = get_spark("lab07")
raw = spark.read.text(events_path()).withColumnRenamed("value", "json")   # JSON kept as a string, like a Kafka value
print("== 1. A string column holding JSON ==")
raw.show(1, truncate=110)

print("== 2. get_json_object: pull one field with a JSONPath, no schema ==")
raw.select(F.get_json_object("json", "$.order.order_id").alias("order_id"),
           F.get_json_object("json", "$.order.customer.city").alias("city"),
           F.get_json_object("json", "$.order.items[0].sku").alias("first_sku"),
           F.get_json_object("json", "$.tags.experiment").alias("experiment")).show(3)
print("    (every result is a STRING)")

print("== 3. schema_of_json + from_json: parse once with a schema ==")
sample = raw.first()["json"]
ddl = spark.range(1).select(F.schema_of_json(F.lit(sample))).first()[0]
print("    schema_of_json(sample):", ddl[:120], "...")
parsed = raw.select(F.from_json("json", ddl).alias("e")).select("e.*")
print("    parsed columns:", parsed.columns)
print("    does the inferred schema contain 'experiment'?", "experiment" in str(ddl),
      "-> the first event had no experiment tag, so tags.experiment is LOST for all",
      parsed.count(), "rows")

print()
print("== 4. from_json with a bad row: NULL (PERMISSIVE), or an error (FAILFAST) ==")
bad = spark.createDataFrame([('{"order_id": 1}',), ('{"order_id": "x"',)], "json STRING")
bad.select("json", F.from_json("json", "order_id INT").alias("p")).show(truncate=False)
try:
    bad.select(F.from_json("json", "order_id INT", {"mode": "FAILFAST"})).collect()
except Exception as e:  # noqa: BLE001
    import re
    m = re.search(r"\[([A-Z_.]+)\][^\n]{0,90}", str(e))
    print("    FAILFAST ->", type(e).__name__, m.group(0) if m else short_error(e, 110))

print()
print("== 5. to_json: struct back to a string (for Kafka, APIs, logs) ==")
ev = spark.read.json(events_path())
ev.select(F.to_json(F.struct("order.order_id", "order.payment")).alias("payload")).show(2, truncate=False)

print("== 6. VARIANT (Spark 4.0): parse once, query any path, no schema ==")
v = raw.select(F.parse_json("json").alias("v"))
print("    type:", v.dtypes)
v.select(F.variant_get("v", "$.order.order_id", "bigint").alias("order_id"),
         F.variant_get("v", "$.order.items[0].price", "double").alias("first_price"),
         F.variant_get("v", "$.tags.experiment", "string").alias("experiment")).filter("experiment IS NOT NULL").show(3)
print("    schema_of_variant:", v.select(F.schema_of_variant("v")).first()[0][:120], "...")
spark.stop()
