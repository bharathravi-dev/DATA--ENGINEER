"""Lab 12: applying a CDC stream to a Delta table with foreachBatch + MERGE, then reading Delta's change data feed.

Round 1: initial inserts + updates + a delete, all in one micro-batch (several changes for one key).
Round 2: more changes, plus a stale duplicate (an old event re-delivered, as at-least-once Kafka can do).
After each round the Delta table must equal the source database.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import BOOTSTRAP, WORK, fresh, get_spark, recreate_topic, show_rows  # noqa: E402
from pipeline.cdc import SourceDB, apply_cdc_batch, publish_debezium  # noqa: E402

T = "foodrun.cdc.restaurants.lab12"
recreate_topic(T, partitions=3)
WORK.mkdir(exist_ok=True)
db = SourceDB(WORK / "lab12_source.db")
spark = get_spark("ch14-lab12")
target, ck = fresh("lab12/dim_restaurants", "lab12/ck")


def run_stream():
    (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("subscribe", T)
     .option("startingOffsets", "earliest").load()
     .writeStream.foreachBatch(lambda df, bid: apply_cdc_batch(spark, df, target))
     .option("checkpointLocation", ck).trigger(availableNow=True).start().awaitTermination())


def compare(label):
    got = {r.restaurant_id: (r.name, r.city, r.rating)
           for r in spark.read.format("delta").load(target).collect()}
    want = db.snapshot()
    print(f"    {label}: delta has {len(got)} rows, source has {len(want)}; equal = {got == want}")
    return got == want


print("== round 1: inserts, two updates to restaurant 1, a delete, in ONE micro-batch ==")
for rid, name, city, rating in [(1, "Dosa Corner", "Pune", 4.1), (2, "Biryani House", "Chennai", 4.4),
                                (3, "Pizza Planet", "Mumbai", 3.9), (4, "Momo Point", "Pune", 4.0)]:
    db.insert(rid, name, city, rating)
db.update(1, rating=4.3)
db.update(1, rating=4.6)
db.delete(4)
publish_debezium(T, db.debezium_events(0))
last = 7
run_stream()
show_rows(spark.read.format("delta").load(target).orderBy("restaurant_id"))
compare("after round 1")

print("\n== round 2: update, delete, re-insert, plus a STALE duplicate of an old event ==")
db.update(2, city="Bengaluru", rating=4.5)
db.delete(3)
db.insert(5, "Tandoor Tales", "Delhi", 4.2)
stale = db.debezium_events(0)[4]           # lsn 5: restaurant 1 rating 4.3 (older than the 4.6 already applied)
publish_debezium(T, db.debezium_events(last) + [stale])
print(f"    re-sent stale event: lsn {stale['value']['source']['lsn']} restaurant 1 rating {stale['value']['after']['rating']}")
run_stream()
show_rows(spark.read.format("delta").load(target).orderBy("restaurant_id"))
compare("after round 2")
print("    restaurant 1 kept rating 4.6: the MERGE only applies a change whose LSN is newer than the row's.")

print("\n== Delta change data feed: what changed in the target, for downstream (gold) jobs ==")
cdf = (spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", 0).load(target)
       .select("_commit_version", "_change_type", "restaurant_id", "city", "rating")
       .orderBy("_commit_version", "restaurant_id", "_change_type"))
show_rows(cdf, limit=30)
print("    version 0 = first batch (create); later versions show update_preimage/postimage pairs, inserts and deletes.")

print("\n== history ==")
show_rows(spark.sql(f"DESCRIBE HISTORY delta.`{target}`").select("version", "operation",
          F.col("operationMetrics.numTargetRowsInserted").alias("ins"), F.col("operationMetrics.numTargetRowsUpdated").alias("upd"),
          F.col("operationMetrics.numTargetRowsDeleted").alias("del")).orderBy("version"))
spark.stop()
