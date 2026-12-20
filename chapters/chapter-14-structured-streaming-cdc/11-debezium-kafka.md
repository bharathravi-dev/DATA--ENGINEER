# 11: Debezium + Kafka

> Debezium is the open-source standard for log-based CDC. It runs as Kafka Connect source connectors (Ch 13 L09), reads the database log and writes one Kafka event per row change. This lesson shows the event format and how keys, partitions and tombstones work, using the lab's simulated log.

## What you'll learn
- The Debezium change event envelope: `op`, `before`, `after`, `source`, `ts_ms`
- Topics, keys and ordering per primary key
- Snapshots, tombstones and compaction
- A real connector config (Postgres)

**Lab:** [project/labs/lab_11_debezium_kafka.py](project/labs/lab_11_debezium_kafka.py) · output in [results/labs/lab_11_debezium_kafka.txt](project/results/labs/lab_11_debezium_kafka.txt) · config [project/cdc/debezium-postgres.json](project/cdc/debezium-postgres.json) ⚠️ NOT RUN

---

## 1. Architecture
```
Postgres WAL ──> Kafka Connect worker (Debezium PostgresConnector) ──> topic foodrun.public.restaurants
                                                                    ──> topic foodrun.public.orders
             Spark Structured Streaming / Flink / sink connectors <──
```
One topic per table: `<topic.prefix>.<schema>.<table>`. Message key = the row's primary key.

## 2. The envelope (lab output, the update of restaurant 1)
```json
{
  "op": "u",
  "ts_ms": 1797316780000,
  "before": {"restaurant_id": 1, "name": "Dosa Corner", "city": "Pune", "rating": 4.1, ...},
  "after":  {"restaurant_id": 1, "name": "Dosa Corner", "city": "Pune", "rating": 4.5, ...},
  "source": {"db": "foodrun", "table": "restaurants", "lsn": 4}
}
```
| `op` | Meaning | before | after |
|---|---|---|---|
| `c` | insert | null | row |
| `u` | update | old row* | new row |
| `d` | delete | old row* | null |
| `r` | read (initial snapshot) | null | row |

\* Postgres sends a full `before` only with `REPLICA IDENTITY FULL`; otherwise just the key. Real Debezium `source` also has `ts_ms`, `txId`, `snapshot`, connector name and more; with the JSON converter and `schemas.enable=true` each message also carries a schema block (turn it off or use Avro + Schema Registry).

## 3. Keys, ordering, tombstones
```
p0 off 0 key={"restaurant_id": 2}  op=c lsn=2 after=4.4
p0 off 1 key={"restaurant_id": 3}  op=c lsn=3 after=3.9
p0 off 2 key={"restaurant_id": 2}  op=u lsn=5 after=4.4
p0 off 3 key={"restaurant_id": 3}  op=d lsn=6 after=None
p0 off 4 key={"restaurant_id": 3}  TOMBSTONE (value=null)
p1 off 0 key={"restaurant_id": 1}  op=c lsn=1 after=4.1
p1 off 1 key={"restaurant_id": 1}  op=u lsn=4 after=4.5
every key lives in exactly one partition: True
```
- Keyed by primary key → all changes of one row are in one partition, **in order**. There's no order across rows/partitions: consumers must not assume it (sort by LSN per key, lesson 12).
- After a delete Debezium sends a **tombstone** (null value). With `cleanup.policy=compact` (Ch 13 L05) the topic eventually keeps only the latest event per key, and the tombstone lets compaction remove deleted keys. A compacted CDC topic is a replayable copy of the table.
- **Initial snapshot** (`snapshot.mode=initial`): on first start Debezium reads the whole table (`op=r`), then switches to streaming from the log position it recorded. Big tables: incremental snapshots via a signal table.

## 4. Operating it
- Watch replication slot lag (Postgres keeps WAL until Debezium confirms).
- Schema changes: Debezium emits them; with Schema Registry, use backward-compatible changes (Ch 13 L08).
- Delivery is **at-least-once**: after a connector restart you can get repeated events. Consumers must be idempotent, which the LSN guard in lesson 12 handles.
- Managed options: AWS DMS, Azure Data Factory / Fabric mirroring, GCP Datastream, Confluent Cloud Debezium connectors, Databricks Lakeflow Connect ⚠️ VERIFY current product names.

## 5. Interview answer
> "Debezium runs on Kafka Connect, reads the WAL or binlog through a replication slot and publishes one event per row change, keyed by primary key, with op, before, after and source metadata like the LSN. Per-key ordering is guaranteed by partitioning on the key. Deletes are followed by tombstones so compacted topics can drop them. It's at-least-once, so the consumer applies changes idempotently ordered by LSN."

---

**Next:** [12: Applying CDC to Delta (`MERGE`, `APPLY CHANGES` / `AUTO CDC`)](12-applying-cdc-to-delta.md)
