# 09: Kafka Connect: Source and Sink Connectors

> Most data enters and leaves Kafka through **Kafka Connect**: a framework that runs connectors from configuration, with offsets, retries and scaling handled for you. This lesson runs a real Connect worker with the file connectors that ship with Kafka.

## What you'll learn
- Workers, connectors, tasks; standalone vs distributed mode
- Source vs sink connectors, converters, single message transforms
- The REST API
- Common connectors in data platforms and when not to use Connect

**Lab:** [project/labs/lab_09_kafka_connect.py](project/labs/lab_09_kafka_connect.py) · output in [results/labs/lab_09_kafka_connect.txt](project/results/labs/lab_09_kafka_connect.txt)

---

## 1. A real worker
```
work/connect/orders.log --FileStreamSource--> topic foodrun.orders-raw.lab09 --FileStreamSink--> work/connect/orders-copy.log
```
```
orders-file-sink     sink   connector RUNNING, tasks ['RUNNING']
orders-file-source   source connector RUNNING, tasks ['RUNNING']
...
sink file now has 8 lines, last: order-8,Chennai,108
topic foodrun.orders-raw.lab09 has 8 messages
```
No code: a worker config (`bootstrap.servers`, converters, where to keep offsets, `plugin.path`) and one properties file per connector. Lines appended to the source file were picked up automatically; the source's position is saved, so a restart doesn't re-send the file.

## 2. The pieces
| Piece | What |
|---|---|
| **Worker** | A JVM process running connectors. **Standalone**: one process, offsets in a local file (the lab). **Distributed**: a group of workers sharing work, with configs, offsets and status in Kafka topics; configured only through the REST API. Production = distributed. |
| **Connector** | Config + logic for one integration (e.g. "this Postgres DB to these topics") |
| **Task** | The unit of parallelism (`tasks.max`); a JDBC source may run one task per table, an S3 sink one per partition set |
| **Converter** | Bytes ↔ Connect's internal records: `StringConverter`, `JsonConverter`, `AvroConverter` (+ Schema Registry) |
| **SMT** (single message transform) | Light per-record changes: rename/drop fields, route to another topic, add timestamps, mask PII |
| **DLQ** | `errors.tolerance=all` + `errors.deadletterqueue.topic.name` for sinks: bad records go aside instead of stopping the connector |

## 3. REST API (distributed mode)
```bash
curl -X POST localhost:8083/connectors -H 'Content-Type: application/json' -d @postgres-source.json   # create
curl localhost:8083/connectors?expand=status                                                         # list + status
curl -X PUT localhost:8083/connectors/<name>/pause                                                    # pause / resume
curl -X POST localhost:8083/connectors/<name>/tasks/0/restart                                         # restart a failed task
```
Keep connector JSON in Git and apply it from CI (Ch 19).

## 4. Connectors you'll meet
| Connector | Direction | Use |
|---|---|---|
| **Debezium** (Postgres, MySQL, SQL Server, Oracle, MongoDB) | Source | Log-based CDC: every insert/update/delete as an event (Ch 14) |
| JDBC source | Source | Query-based polling (incrementing id / timestamp column); misses deletes |
| S3 / GCS / ADLS sink | Sink | Raw events to the lake as Parquet/Avro/JSON, partitioned by time |
| Snowflake, BigQuery, Redshift sinks | Sink | Events straight into the warehouse |
| Elasticsearch / OpenSearch sink | Sink | Search indexes |
| MirrorMaker 2 | Both | Replicate topics between clusters/regions |

Managed options: Confluent Cloud connectors, Amazon MSK Connect, Event Hubs' Kafka endpoint with Connect ⚠️ VERIFY.

## 5. Connect vs Spark vs custom code
- **Connect** for moving data with little transformation: DB → Kafka, Kafka → S3/warehouse. Reliable, scalable, no code.
- **Spark Structured Streaming** (Ch 14) when you need joins, aggregations, MERGE into Delta, or complex quality logic.
- **Custom consumers** for application logic (notifications, fraud rules).
A common lakehouse pattern: Debezium (Connect) → Kafka → Spark → Delta (bronze/silver).

## Try it
1. Stop the worker after step 2 (kill the process), append two lines, restart. Does the sink get only the new lines?
2. Add an SMT to the source config: `transforms=ts` `transforms.ts.type=org.apache.kafka.connect.transforms.InsertHeader` ... (find the right SMT to add a static field ⚠️ look up which built-in SMTs work with schemaless strings).
3. Write the JSON config for a JDBC source that polls `orders` by `updated_at` every 10 s ⚠️ needs the Confluent JDBC connector, NOT RUN.

## Key takeaways
- Connect runs integrations from config: workers, connectors, tasks, converters, SMTs.
- Production uses distributed mode with the REST API; offsets live in Kafka.
- Debezium CDC sources and object-store/warehouse sinks are the data engineer's staples.

Next: [10: KRaft](10-kraft.md)
