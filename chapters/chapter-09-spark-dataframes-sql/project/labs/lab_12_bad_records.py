"""Lab for lesson 12: reading messy CSV and JSON: PERMISSIVE, DROPMALFORMED, FAILFAST, columnNameOfCorruptRecord."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab13")
d = os.path.join(WORK, "lab13"); os.makedirs(d, exist_ok=True)
csv = os.path.join(d, "orders.csv")
with open(csv, "w") as f:
    f.write("order_id,restaurant_id,total_amount,status\n")
    f.write("1,2,250.0,DELIVERED\n")
    f.write("2,4,abc,DELIVERED\n")          # amount not a number
    f.write("3,1,410.0\n")                    # missing a column
    f.write("4,5,99.5,CANCELLED,extra\n")    # extra column
    f.write("5,3,600.0,DELIVERED\n")
schema = "order_id INT, restaurant_id INT, total_amount DOUBLE, status STRING, _corrupt_record STRING"

print("== 1. The three modes on 5 rows (2 good, 3 bad) ==")
for mode in ["PERMISSIVE", "DROPMALFORMED", "FAILFAST"]:
    try:
        df = spark.read.option("header", True).option("mode", mode).schema(schema).csv(csv)
        rows = df.collect()
        print("    %-14s rows=%d" % (mode, len(rows)))
        for r in rows:
            print("        ", tuple(r))
    except Exception as e:  # noqa: BLE001
        print("    %-14s FAILED: %s" % (mode, short_error(e, 110)))

print()
print("== 2. PERMISSIVE: split good and bad (cache first!) ==")
df = spark.read.option("header", True).schema(schema).csv(csv).cache()
good = df.filter("_corrupt_record IS NULL").drop("_corrupt_record")
bad = df.filter("_corrupt_record IS NOT NULL")
print("    good:", good.count(), "| bad:", bad.count())
bad.select("order_id", "_corrupt_record").show(truncate=False)

print("== 3. JSON with a broken line ==")
js = os.path.join(d, "events.json")
with open(js, "w") as f:
    f.write('{"order_id": 1, "status": "DELIVERED"}\n{"order_id": 2, "status": \n{"order_id": 3, "status": "CANCELLED"}\n')
j = spark.read.json(js)
print("    inferred columns:", j.columns)
j.show(truncate=False)

print("== 4. ANSI mode: casting bad strings ==")
t = spark.createDataFrame([("12.5",), ("abc",)], "v STRING")
try:
    t.select(F.col("v").cast("double")).collect()
    print("    cast('abc' as double) -> NULL (ANSI off)")
except Exception as e:  # noqa: BLE001
    print("    cast('abc' as double) ->", short_error(e, 90))
print("    try_cast instead      ->", [r[0] for r in t.select(F.expr("try_cast(v AS DOUBLE)")).collect()])
print("    spark.sql.ansi.enabled =", spark.conf.get("spark.sql.ansi.enabled"))
spark.stop()
