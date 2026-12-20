# 04: Bronze: Streaming Kafka into Delta

> Bronze is the platform's memory: every message, exactly as received, with where it came from. If silver has a bug, you fix the code and rebuild from bronze. Keep it boring and complete.

**Code:** [project/pipeline/bronze_stream.py](project/pipeline/bronze_stream.py).

---

## 1. One streaming query for all topics
```python
raw = (spark.readStream.format("kafka")
       .option("kafka.bootstrap.servers", KAFKA)
       .option("subscribePattern", r"foodrun\.public\..*|app\.events")
       .option("startingOffsets", "earliest")
       .option("failOnDataLoss", "true")
       .load())
out = raw.select("topic", "partition", "offset", col("key").cast("string"), col("value").cast("string"),
                 col("timestamp").alias("kafka_ts"), current_timestamp().alias("ingested_at"))
(out.writeStream.format("delta")
    .option("checkpointLocation", "lake/_checkpoints/bronze_kafka_raw")
    .partitionBy("topic")
    .trigger(availableNow=True)
    .start("lake/bronze/kafka_raw"))
```
| Choice | Why |
|---|---|
| Store `value` as a string, unparsed | Parsing can fail or change; bronze must never lose a message |
| Keep `topic`, `partition`, `offset` | Lineage and exact replay; dedupe key for the raw layer |
| `subscribePattern` | New CDC tables are picked up without code changes |
| `failOnDataLoss=true` | If Kafka deleted data we hadn't read (retention), stop loudly |
| `partitionBy("topic")` | Silver reads one topic without scanning the others |

## 2. `availableNow`: streaming code, batch schedule
`trigger(availableNow=True)` reads everything new since the checkpoint (in several micro-batches if needed), writes it, and **stops**. The scheduler runs it at 06:00. To go near-real-time later, change to `trigger(processingTime="1 minute")` and keep it running: same code, same checkpoint (ADR 0002).

## 3. Exactly-once into Delta
The checkpoint stores Kafka offsets per batch, and the Delta sink commits each batch with its batch id. If the job dies mid-batch, the rerun re-reads the same offsets and Delta skips the batch id it already committed. Result from the run:
```
bronze_kafka ok  new_rows=3475      ← day 1 (2480 events + 350 orders + 605 customers + 40 restaurants)
bronze_kafka ok  new_rows=0         ← run again: nothing new, nothing duplicated
```

## 4. Bronze housekeeping
| Task | How |
|---|---|
| Retention | Keep bronze longer than Kafka (Kafka 7 days; bronze 90+ days or forever in cheap storage) |
| Small files | Many small micro-batches → `OPTIMIZE` weekly (Ch 11) |
| PII | Bronze holds raw PII: restrict access tightly; mask in silver |
| Never update bronze | If a message was wrong, the fix happens downstream |

## Check yourself
1. Why not parse JSON in bronze?
2. What happens if you delete the bronze checkpoint and rerun?
3. Kafka retention is 7 days and the job was down for 9. What does `failOnDataLoss` do, and how do you recover?

---

**Next:** [05: Ingesting a REST API](05-api-ingestion.md)
