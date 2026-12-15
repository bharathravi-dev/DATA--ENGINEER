"""Bronze: append NEW landing files to the bronze Delta table, exactly once.

Idempotent: bronze remembers which file every row came from (_source_file).
Run it twice with no new files and it adds nothing.
"""
import glob
import os

from lakelib import BRONZE, EVENT_DDL, LANDING, get_spark, last_metrics
from pyspark.sql import functions as F

spark = get_spark("bronze")

# 1. Which landing files has bronze already loaded?
landed = sorted(os.path.basename(p) for p in glob.glob(os.path.join(LANDING, "events_*.json")))
done = set()
if os.path.exists(os.path.join(BRONZE, "_delta_log")):
    done = {r[0] for r in spark.read.format("delta").load(BRONZE).select("_source_file").distinct().collect()}
new = [f for f in landed if f not in done]
print("    landing files: %d, already in bronze: %d, new: %d" % (len(landed), len(done), len(new)))

# 2. Append each new file, as-is, plus two columns that say where and when it came from.
for name in new:
    df = (
        spark.read.schema(EVENT_DDL).json(os.path.join(LANDING, name))
        .withColumn("_source_file", F.lit(name))
        .withColumn("_ingested_at", F.current_timestamp())
    )
    df.write.format("delta").mode("append").save(BRONZE)
    version, op, metrics = last_metrics(spark, BRONZE, ["numOutputRows"])
    print("    %s -> bronze v%d %s (%s)" % (name, version, op, metrics))

if os.path.exists(os.path.join(BRONZE, "_delta_log")):
    print("    bronze now has %d rows" % spark.read.format("delta").load(BRONZE).count())
