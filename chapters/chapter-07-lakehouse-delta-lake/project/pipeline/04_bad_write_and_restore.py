"""A buggy job multiplies one day's amounts by 100. Find it, RESTORE silver, fix gold.

1. note the good silver version,
2. the bug: UPDATE total_amount = total_amount * 100 for 2026-03-03,
3. gold picks it up through the change feed (revenue x100),
4. DESCRIBE HISTORY shows which version did it,
5. RESTORE silver to the good version; look at what RESTORE puts in the change feed,
6. run gold again: revenue is back.
"""
from lakelib import SILVER, get_spark, show_gold, table_version, update_gold
from pyspark.sql import functions as F

spark = get_spark("restore")
BAD_DAY = "2026-03-03"

# 1. The last good version.
good = table_version(spark, SILVER)
print("    last good silver version: v%d" % good)

# 2. The bug.
spark.sql("UPDATE delta.`%s` SET total_amount = total_amount * 100 WHERE order_date = DATE'%s'" % (SILVER, BAD_DAY))
print("    buggy job ran: UPDATE ... SET total_amount = total_amount * 100 WHERE order_date = %s" % BAD_DAY)

# 3. Gold follows silver, bug and all.
update_gold(spark)
show_gold(spark)

# 4. Who did it? The history says.
print("    silver history (last 3):")
for r in spark.sql("DESCRIBE HISTORY delta.`%s` LIMIT 3" % SILVER).collect():
    m = r["operationMetrics"] or {}
    print("      v%d %-8s numUpdatedRows=%s" % (r["version"], r["operation"], m.get("numUpdatedRows", "-")))

# 5. Undo it.
spark.sql("RESTORE TABLE delta.`%s` TO VERSION AS OF %d" % (SILVER, good))
restored = table_version(spark, SILVER)
m = spark.sql("DESCRIBE HISTORY delta.`%s` LIMIT 1" % SILVER).collect()[0]["operationMetrics"]
print("    RESTORE -> silver v%d (num_removed_file_count=%s, num_restored_file_count=%s)"
      % (restored, m.get("numRemovedFiles"), m.get("numRestoredFiles")))

feed = (
    spark.read.format("delta").option("readChangeFeed", "true")
    .option("startingVersion", restored).option("endingVersion", restored).load(SILVER)
)
counts = {r["_change_type"]: r["count"] for r in feed.groupBy("_change_type").count().collect()}
print("    what RESTORE wrote to the change feed: %s" % (dict(sorted(counts.items())) or "nothing"))
print("    revenue for %s in silver now: %d" % (BAD_DAY, spark.read.format("delta").load(SILVER)
      .filter(F.col("order_date") == BAD_DAY).filter("status = 'DELIVERED'")
      .agg(F.sum("total_amount")).collect()[0][0]))

# 6. Gold catches up.
update_gold(spark)
show_gold(spark)
