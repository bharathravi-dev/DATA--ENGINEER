# 02: Sources (Kafka, Files, Auto Loader) and Sinks (Delta, Kafka) ⭐

> Where data comes from decides whether you can get exactly-once. A source must be **replayable** (it can give the same data again for an offset range); a sink must be **idempotent** (writing the same batch twice changes nothing). Kafka + Delta has both, which is why it's the default lakehouse streaming pair.

## What you'll learn
- The Kafka source schema and its key options
- Files as a source, and Databricks Auto Loader
- Delta and Kafka sinks, and the guarantee each gives
- The bronze → silver pattern with a Delta table as a streaming source

**Lab:** [project/labs/lab_02_sources_and_sinks.py](project/labs/lab_02_sources_and_sinks.py) · output in [results/labs/lab_02_sources_and_sinks.txt](project/results/labs/lab_02_sources_and_sinks.txt)

---

## 1. The Kafka source
```
root
 |-- key: binary          |-- partition: integer      |-- timestamp: timestamp
 |-- value: binary        |-- offset: long            |-- timestampType: integer
 |-- topic: string
```
Every row is a Kafka record; your data is in `value` as bytes: `F.from_json(F.col("value").cast("string"), schema)` (or `from_avro` with Schema Registry, Ch 13 L08).

| Option | Meaning |
|---|---|
| `subscribe` / `subscribePattern` / `assign` | Which topics/partitions |
| `startingOffsets` | `latest` (default for streams), `earliest`, or JSON per partition. **Only used when there is no checkpoint** |
| `maxOffsetsPerTrigger` | Cap records per batch: protects the first run after downtime |
| `failOnDataLoss` | `true` (default): fail if offsets you need were deleted by retention. Don't silence it without thinking |
| `kafka.*` | Passed to the Kafka client: `kafka.security.protocol`, `kafka.sasl.jaas.config`, ... |

Lab: 301 records with `maxOffsetsPerTrigger=100` became **4 batches [98, 99, 98, 6]** (the cap is split across partitions proportionally, so not exactly 100).

Spark doesn't commit offsets to Kafka consumer groups: it tracks them in its own checkpoint. Kafka lag tools won't show a Spark query's progress unless you look at the checkpoint or the query's progress metrics.

## 2. Files and Auto Loader
- `spark.readStream.format("json").schema(s).load(dir)`: the file source lists the directory each batch and remembers seen files in `checkpoint/sources/`. Schema is required (no inference on streams by default). Options: `maxFilesPerTrigger`, `latestFirst`, `cleanSource` (archive/delete processed files).
- Listing a big bucket every batch gets slow and expensive. **Auto Loader** (Databricks, `format("cloudFiles")`) solves it with file notification (cloud queue events) or incremental listing, keeps discovered files in RocksDB, and infers and **evolves the schema** (`cloudFiles.schemaLocation`, `cloudFiles.schemaEvolutionMode`, `_rescued_data` column for unexpected fields).

```python
# ⚠️ NOT RUN (Databricks only)
(spark.readStream.format("cloudFiles")
   .option("cloudFiles.format", "json")
   .option("cloudFiles.schemaLocation", "/chk/orders_schema")
   .load("s3://foodrun-landing/orders/")
   .writeStream.option("checkpointLocation", "/chk/orders_bronze")
   .trigger(availableNow=True).toTable("bronze.orders"))
```

## 3. Sinks
| Sink | Guarantee | Notes |
|---|---|---|
| **Delta** (`format("delta")`, `toTable`) | Exactly-once | Each batch is one Delta commit tagged with query id + batch id; a re-run is skipped |
| **Kafka** | At-least-once | Needs `value` (and optional `key`, `topic`) columns; a retried batch may write twice, so consumers must dedupe |
| `foreachBatch` | Whatever you build | Run any batch code per micro-batch (lesson 09) |
| `foreach` | At-least-once | Per row; rarely the right choice |
| `console`, `memory` | Testing only | `memory` keeps results in the driver |

Lab: "97 records in foodrun.orders-big.lab14 (orders with amount >= 1000: 97)": a filter stream written back to Kafka, the usual way to route events to other services.

## 4. Bronze → silver with Delta as a source
```
Kafka ──stream──> bronze (raw value + topic/partition/offset, append)
                     └──stream (Delta source)──> silver (parsed, typed, bad records filtered)
```
Lab: bronze 301 rows; silver 300 rows because the malformed record's `from_json` gave `order_id NULL` and was filtered. In production send such rows to a quarantine table instead of silently dropping them (Ch 20). Keeping bronze raw means you can rebuild silver after a bug: replay is a feature.

A Delta table as a streaming source reads new commits; options `maxFilesPerTrigger`, `maxBytesPerTrigger`, `startingVersion`, `skipChangeCommits` (ignore updates/deletes in the source; by default a non-append change to a streaming source fails the query), or `readChangeFeed` to stream row-level changes (lesson 12).

## 5. Interview answer
> "Exactly-once needs a replayable source and an idempotent sink. Kafka can replay an offset range and Delta skips a batch it already committed, so Kafka → Delta is exactly-once. Writing back to Kafka is at-least-once, so downstream consumers dedupe on an event id."

---

**Next:** [03: Output Modes: Append, Update, Complete](03-output-modes.md)
