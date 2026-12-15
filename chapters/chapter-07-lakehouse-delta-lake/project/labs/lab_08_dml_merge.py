"""Lab for lesson 08: UPDATE, DELETE and MERGE on a Delta table, and what each one rewrites.

Prints:
  1. UPDATE and DELETE metrics (rows changed vs files rewritten)
  2. an upsert MERGE: update matched orders, insert new ones
  3. MERGE with WHEN NOT MATCHED BY SOURCE (delete what the source no longer has)
  4. the classic MERGE error: two source rows for one target row, and the fix
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from delta.tables import DeltaTable
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import ORDER_DDL, fresh_dir, get_spark, make_orders, short_error

spark = get_spark("lab08")
path = os.path.join(fresh_dir("lab08"), "orders")
T = "delta.`%s`" % path
orders = spark.createDataFrame(make_orders(1000), ORDER_DDL)
orders.repartition(4).write.format("delta").save(path)


def last_metrics(keys):
    m = spark.sql("DESCRIBE HISTORY %s LIMIT 1" % T).first()["operationMetrics"]
    return ", ".join("%s=%s" % (k, m[k]) for k in keys if k in m)


print("== 1. UPDATE and DELETE ==")
spark.sql("UPDATE %s SET status = 'REFUNDED' WHERE order_id = 7" % T)
print("    UPDATE 1 row   :", last_metrics(["numUpdatedRows", "numCopiedRows", "numRemovedFiles", "numAddedFiles"]))
spark.sql("DELETE FROM %s WHERE status = 'CANCELLED'" % T)
print("    DELETE by value:", last_metrics(["numDeletedRows", "numCopiedRows", "numRemovedFiles", "numAddedFiles"]))
print("    rows now       :", spark.read.format("delta").load(path).count())

print()
print("== 2. MERGE: an upsert ==")
# Today's feed: 3 known orders changed status, plus 2 brand-new orders.
changes = spark.createDataFrame(
    [r for r in make_orders(1000) if r["order_id"] in (1, 2, 3)] + make_orders(2, first_id=5001, seed=9),
    ORDER_DDL,
).withColumn("status", F.when(F.col("order_id") <= 3, F.lit("OUT_FOR_DELIVERY")).otherwise(F.col("status")))
changes.createOrReplaceTempView("changes")
spark.sql("""
    MERGE INTO %s AS t
    USING changes AS s
    ON t.order_id = s.order_id
    WHEN MATCHED THEN UPDATE SET t.status = s.status
    WHEN NOT MATCHED THEN INSERT *
""" % T)
print("    metrics:", last_metrics(["numSourceRows", "numTargetRowsUpdated", "numTargetRowsInserted",
                                   "numTargetRowsDeleted", "numTargetFilesRemoved", "numTargetFilesAdded"]))
spark.sql("SELECT order_id, status FROM %s WHERE order_id IN (1, 2, 3, 5001, 5002) ORDER BY order_id" % T).show()

print("== 3. MERGE ... WHEN NOT MATCHED BY SOURCE THEN DELETE ==")
# A small "menu" table: the source is the full, current list of restaurants.
rpath = os.path.join(os.path.dirname(path), "restaurants")
spark.createDataFrame([(1, "Biryani Junction"), (2, "Udupi Upahar"), (3, "Punjab Dhaba"), (4, "Slice Street")],
                      "restaurant_id INT, name STRING").write.format("delta").save(rpath)
latest = spark.createDataFrame([(1, "Biryani Junction"), (2, "Udupi Upahar Express"), (5, "Chennai Tiffins")],
                               "restaurant_id INT, name STRING")
(DeltaTable.forPath(spark, rpath).alias("t")
    .merge(latest.alias("s"), "t.restaurant_id = s.restaurant_id")
    .whenMatchedUpdate(condition="t.name <> s.name", set={"name": "s.name"})
    .whenNotMatchedInsertAll()
    .whenNotMatchedBySourceDelete()
    .execute())
m = spark.sql("DESCRIBE HISTORY delta.`%s` LIMIT 1" % rpath).first()["operationMetrics"]
print("    updated=%s inserted=%s deleted=%s" % (m["numTargetRowsUpdated"], m["numTargetRowsInserted"],
                                                m["numTargetRowsDeleted"]))
print("    table now:", [tuple(r) for r in spark.read.format("delta").load(rpath).orderBy("restaurant_id").collect()])

print()
print("== 4. Two source rows for the same order ==")
dupes = spark.createDataFrame([(10, "OUT_FOR_DELIVERY", "2026-03-01 12:00:00"),
                               (10, "DELIVERED", "2026-03-01 12:40:00")],
                              "order_id BIGINT, status STRING, event_ts STRING")
dupes.createOrReplaceTempView("dupes")
merge_sql = """
    MERGE INTO %s AS t USING {src} AS s ON t.order_id = s.order_id
    WHEN MATCHED THEN UPDATE SET t.status = s.status
""" % T
try:
    spark.sql(merge_sql.format(src="dupes"))
except Exception as e:  # noqa: BLE001
    print("    MERGE FAILED:", short_error(e, 170))

# The fix: keep only the latest event per order before merging.
w = Window.partitionBy("order_id").orderBy(F.col("event_ts").desc())
dupes.withColumn("rn", F.row_number().over(w)).where("rn = 1").drop("rn").createOrReplaceTempView("latest_only")
spark.sql(merge_sql.format(src="latest_only"))
print("    after de-duplicating:", spark.sql("SELECT order_id, status FROM %s WHERE order_id = 10" % T).first().asDict())
