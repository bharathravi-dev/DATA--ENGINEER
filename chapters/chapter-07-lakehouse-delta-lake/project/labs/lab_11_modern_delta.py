"""Lab for lesson 11: liquid clustering, Change Data Feed, deletion vectors.

Prints:
  1. a table created with CLUSTER BY (city); OPTIMIZE clusters it; DESCRIBE DETAIL shows it;
     the clustering key can be changed later with ALTER TABLE ... CLUSTER BY
  2. Change Data Feed: insert, update, delete -> the _change_type rows for each version
  3. DELETE of 1 row: without deletion vectors (file rewritten) vs with them (tiny .bin file)
     then REORG TABLE ... APPLY (PURGE) to really rewrite the files
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pyspark.sql import functions as F

from common import ORDER_DDL, fresh_dir, get_spark, make_orders, short_error

spark = get_spark("lab11")
root = fresh_dir("lab11")


def files_on_disk(path, ext):
    return sorted(f for f in os.listdir(path) if f.endswith(ext))


def metrics(path, *keys):
    m = spark.sql("DESCRIBE HISTORY delta.`%s` LIMIT 1" % path).first()["operationMetrics"]
    return " ".join("%s=%s" % (k, m.get(k)) for k in keys)


# ------------------------------------------------------------------ 1
print("== 1. Liquid clustering ==")
p1 = os.path.join(root, "clustered")
spark.sql("CREATE TABLE delta.`%s` (%s) USING delta CLUSTER BY (city)" % (p1, ORDER_DDL))
for i in range(4):
    spark.createDataFrame(make_orders(5000, first_id=1 + i * 5000, seed=20 + i), ORDER_DDL) \
        .write.format("delta").mode("append").save(p1)
d = spark.sql("DESCRIBE DETAIL delta.`%s`" % p1).first()
print("    clusteringColumns:", d["clusteringColumns"], "| numFiles before OPTIMIZE:", d["numFiles"])
spark.sql("OPTIMIZE delta.`%s`" % p1)
d = spark.sql("DESCRIBE DETAIL delta.`%s`" % p1).first()
print("    numFiles after OPTIMIZE:", d["numFiles"])
print("    table features:", sorted(d["tableFeatures"]))
spark.sql("ALTER TABLE delta.`%s` CLUSTER BY (city, order_date)" % p1)
print("    after ALTER ... CLUSTER BY (city, order_date):",
      spark.sql("DESCRIBE DETAIL delta.`%s`" % p1).first()["clusteringColumns"])
try:
    spark.sql("CREATE TABLE delta.`%s` (%s) USING delta PARTITIONED BY (city) CLUSTER BY (status)"
              % (os.path.join(root, "both"), ORDER_DDL))
    print("    PARTITIONED BY + CLUSTER BY: accepted")
except Exception as e:  # noqa: BLE001
    print("    PARTITIONED BY + CLUSTER BY ->", short_error(e, 120))

# ------------------------------------------------------------------ 2
print()
print("== 2. Change Data Feed ==")
p2 = os.path.join(root, "cdf")
spark.sql("CREATE TABLE delta.`%s` (%s) USING delta TBLPROPERTIES (delta.enableChangeDataFeed = true)"
          % (p2, ORDER_DDL))                                                            # v0
spark.createDataFrame(make_orders(10), ORDER_DDL).write.format("delta").mode("append").save(p2)  # v1
spark.sql("UPDATE delta.`%s` SET status = 'REFUNDED' WHERE order_id = 3" % p2)             # v2
spark.sql("DELETE FROM delta.`%s` WHERE order_id = 7" % p2)                                # v3
changes = (spark.read.format("delta").option("readChangeFeed", "true")
           .option("startingVersion", 1).load(p2))
print("    extra columns:", [c for c in changes.columns if c.startswith("_")])
(changes.groupBy("_commit_version", "_change_type").count()
 .orderBy("_commit_version", "_change_type").show(truncate=False))
print("    the UPDATE as two rows (old image, new image):")
(changes.where("_commit_version = 2").select("order_id", "status", "_change_type").show())
print("    _change_data folder:", files_on_disk(os.path.join(p2, "_change_data"), ".parquet")[:3])
print("    reading from version 2 only:",
      spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", 2)
      .load(p2).count(), "change rows")

# ------------------------------------------------------------------ 3
print()
print("== 3. Deletion vectors ==")
for dv in ("false", "true"):
    p3 = os.path.join(root, "dv_" + dv)
    spark.sql("CREATE TABLE delta.`%s` (%s) USING delta TBLPROPERTIES (delta.enableDeletionVectors = %s)"
              % (p3, ORDER_DDL, dv))
    spark.createDataFrame(make_orders(100000), ORDER_DDL).coalesce(1) \
        .write.format("delta").mode("append").save(p3)
    spark.sql("DELETE FROM delta.`%s` WHERE order_id = 42" % p3)
    print("    deletion vectors %-5s: %s" % (dv, metrics(
        p3, "numDeletedRows", "numCopiedRows", "numRemovedFiles", "numAddedFiles",
        "numDeletionVectorsAdded")))
    print("        rows now:", spark.read.format("delta").load(p3).count(),
          "| parquet files:", len(files_on_disk(p3, ".parquet")),
          "| .bin files:", files_on_disk(p3, ".bin"))

# p3 is now the table WITH deletion vectors
spark.sql("REORG TABLE delta.`%s` APPLY (PURGE)" % p3)
print("    REORG ... APPLY (PURGE):", metrics(p3, "numRemovedFiles", "numAddedFiles", "numDeletionVectorsRemoved"))
print("        rows now:", spark.read.format("delta").load(p3).count(),
      "| order 42 present:", spark.read.format("delta").load(p3).where(F.col("order_id") == 42).count())
