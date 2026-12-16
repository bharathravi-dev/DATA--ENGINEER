"""Bronze: copy every Kafka message (CDC + clickstream) into one Delta table, untouched.

Structured Streaming with trigger(availableNow=True): read everything new since the
last checkpoint, write it, stop. Run it every few minutes or once per day; the
checkpoint makes reruns pick up exactly where the last run stopped, and the Delta
sink commits each batch atomically with its offsets, so nothing is lost or doubled.
"""
from __future__ import annotations

from pyspark.sql import functions as F

from pipeline.common import BRONZE, CFG, CHECKPOINTS, KAFKA


def run(spark) -> dict:
    target = BRONZE / "kafka_raw"
    raw = (spark.readStream.format("kafka")
           .option("kafka.bootstrap.servers", KAFKA)
           .option("subscribePattern", CFG["kafka"]["topics_pattern"])
           .option("startingOffsets", "earliest")
           .option("failOnDataLoss", "true")
           .load())
    out = raw.select(
        "topic", "partition", "offset",
        F.col("key").cast("string").alias("key"),
        F.col("value").cast("string").alias("value"),
        F.col("timestamp").alias("kafka_ts"),
        F.current_timestamp().alias("ingested_at"),
    )
    q = (out.writeStream.format("delta")
         .option("checkpointLocation", str(CHECKPOINTS / "bronze_kafka_raw"))
         .partitionBy("topic")
         .trigger(availableNow=True)
         .start(str(target)))
    q.awaitTermination()
    rows = sum(p["numInputRows"] for p in q.recentProgress) if q.recentProgress else 0
    return {"new_rows": rows}
