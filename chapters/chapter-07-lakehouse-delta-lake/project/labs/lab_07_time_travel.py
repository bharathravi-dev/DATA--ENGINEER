"""Lab for lesson 07: read old versions of a table, and undo a bad write with RESTORE.

Prints:
  1. DESCRIBE HISTORY after four commits
  2. reading by version and by timestamp
  3. comparing two versions (what changed?)
  4. RESTORE after a bad write, and what history looks like after it
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, fresh_dir, get_spark, history, make_orders, short_error

spark = get_spark("lab07")
path = os.path.join(fresh_dir("lab07"), "orders")
T = "delta.`%s`" % path

spark.createDataFrame(make_orders(1000), ORDER_DDL).coalesce(1).write.format("delta").save(path)   # v0
spark.createDataFrame(make_orders(500, first_id=1001, seed=8), ORDER_DDL) \
    .coalesce(1).write.format("delta").mode("append").save(path)                                  # v1
spark.sql("UPDATE %s SET status = 'REFUNDED' WHERE status = 'CANCELLED'" % T)                      # v2
spark.sql("DELETE FROM %s WHERE city = 'Chennai'" % T)                                             # v3

print("== 1. DESCRIBE HISTORY ==")
history(spark, path, ["numOutputRows", "numUpdatedRows", "numDeletedRows"])


def summary(df):
    r = df.agg(F.count("*").alias("rows"), F.sum("total_amount").alias("revenue"),
               F.sum(F.when(F.col("status") == "REFUNDED", 1).otherwise(0)).alias("refunded")).first()
    return "rows=%-5d revenue=%-8d refunded=%d" % (r["rows"], r["revenue"], r["refunded"])


print()
print("== 2. Read old versions ==")
for v in range(4):
    df = spark.read.format("delta").option("versionAsOf", v).load(path)
    print("    versionAsOf %d   : %s" % (v, summary(df)))
print("    SQL VERSION AS OF 1 :", summary(spark.sql("SELECT * FROM %s VERSION AS OF 1" % T)))

# Format the time inside Spark (session time zone = UTC). collect()-ing a
# timestamp into Python turns it into your laptop's local time instead.
ts1 = spark.sql("DESCRIBE HISTORY %s" % T).where("version = 1") \
    .select(F.date_format("timestamp", "yyyy-MM-dd HH:mm:ss.SSS").alias("t")).first()["t"]
print("    timestampAsOf '%s' (the time of v1):" % ts1)
print("                       ", summary(spark.read.format("delta").option("timestampAsOf", ts1).load(path)))
try:
    spark.read.format("delta").option("timestampAsOf", "2020-01-01").load(path).count()
except Exception as e:  # noqa: BLE001
    print("    timestampAsOf 2020-01-01 (before the table existed):")
    print("     ", short_error(e, 160))

print()
print("== 3. What changed between v1 and v3? ==")
v1 = spark.read.format("delta").option("versionAsOf", 1).load(path)
v3 = spark.read.format("delta").option("versionAsOf", 3).load(path)
print("    rows in v1 but not in v3 :", v1.exceptAll(v3).count())
print("    rows in v3 but not in v1 :", v3.exceptAll(v1).count())
print("    removed by city          :", {r["city"]: r["count"] for r in v1.exceptAll(v3).groupBy("city").count().collect()})

print()
print("== 4. A bad write, then RESTORE ==")
spark.sql("UPDATE %s SET total_amount = total_amount * 100" % T)                                  # v4 (the bug)
print("    after the bug (v4)       :", summary(spark.read.format("delta").load(path)))
m = spark.sql("RESTORE TABLE %s TO VERSION AS OF 3" % T).first().asDict()
print("    RESTORE metrics          :", m)
print("    after RESTORE            :", summary(spark.read.format("delta").load(path)))
print("    history now:")
history(spark, path)
print("    the bug is still readable:", summary(spark.read.format("delta").option("versionAsOf", 4).load(path)))
