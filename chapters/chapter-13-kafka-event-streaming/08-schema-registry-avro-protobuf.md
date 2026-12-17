# 08: Schema Registry, Avro and Protobuf

> Kafka stores bytes. Producers and consumers written by different teams, deployed at different times, must agree on what those bytes mean. A **schema registry** plus a binary format (Avro or Protobuf) and **compatibility rules** make that agreement enforceable. This lesson implements the moving parts so you can see exactly what happens.

## What you'll learn
- JSON vs Avro vs Protobuf for events
- What a schema registry does; subjects, versions, ids; the wire format
- Compatibility modes and which changes are safe
- How Spark and Connect use the registry

**Lab:** [project/labs/lab_08_schema_registry_avro.py](project/labs/lab_08_schema_registry_avro.py) (a tiny in-memory registry + real Avro via fastavro + real Kafka) · output in [results/labs/lab_08_schema_registry_avro.txt](project/results/labs/lab_08_schema_registry_avro.txt). A real Confluent/Apicurio/Glue registry is a separate service: ⚠️ NOT RUN here.

---

## 1. Why not just JSON?
| | JSON | Avro | Protobuf |
|---|---|---|---|
| Size | Field names in every message | Compact binary, no field names | Compact binary, field numbers |
| Schema | Optional (JSON Schema) | Required, JSON-defined | Required, `.proto` IDL |
| Evolution rules | Informal | Defaults + resolution rules | Field numbers, optional fields |
| Typical in | APIs, quick starts | Data platforms, Kafka Connect, Hadoop | Microservices (gRPC) |

```
JSON 86 bytes vs Avro 28 bytes (5 of them are the header); field names aren't repeated in Avro
```
At billions of events a day, 3× smaller messages mean less disk, network and cost. The bigger win is the **contract**: a producer can't publish data the schema doesn't allow.

## 2. What the registry does
1. **Stores schemas** under a **subject** (by default `<topic>-value` and `<topic>-key`), each with versions and a global **id**.
2. **Checks compatibility** when a new version is registered, and rejects breaking changes.
3. **Serves schemas by id** so consumers can decode any message.

Each message carries the id, not the schema (the Confluent wire format):
```
header bytes: 00 00 00 00 01 -> magic 0, schema id 1
```
1 magic byte + 4-byte schema id + Avro binary. Serializers cache schemas, so the registry is called once per schema, not per message.

## 3. Evolving a schema
```
v1 registered with id 1
v2 (+ optional coupon_code with default null) accepted, id 2
v3 (+ delivery_fee without default) REJECTED: incompatible with v2: ["new field 'delivery_fee' has no default"]
v3 (city string -> int) REJECTED: incompatible with v2: ["field 'city' changed type string -> int"]
```
Then old and new producers write to the same topic and a v2 consumer reads both:
```
written with schema id 1, read as v2: {..., 'city': 'Bengaluru', 'coupon_code': None}
written with schema id 2, read as v2: {..., 'city': 'Bengaluru', 'coupon_code': 'FIRST50'}
```
Avro **schema resolution** fills `coupon_code` from the default for old records.

## 4. Compatibility modes
| Mode | Guarantee | Safe changes | Deploy order |
|---|---|---|---|
| **BACKWARD** (Confluent default) | New schema reads old data | Add field **with default**, delete field | Consumers first |
| **FORWARD** | Old schema reads new data | Add field, delete field **with default** | Producers first |
| **FULL** | Both | Add/delete fields **with defaults** | Any order |
| `*_TRANSITIVE` | Against **all** previous versions, not just the last | | |
| NONE | No checks | Anything (and anything can break) | |

Never safe without a migration: renaming a field (it's a delete + add), changing a type incompatibly, changing the key schema (it changes partitioning). For big changes, publish to a new topic (`orders.v2`).

## 5. Protobuf in one paragraph
Fields have **numbers** that never change; add new fields with new numbers; never reuse a deleted number (mark it `reserved`); in proto3 every field is optional with a zero default, which makes most additions backward and forward compatible. Registries support Protobuf and JSON Schema with the same subject/version/compatibility model.

## 6. In the data platform
- **Spark**: `from_avro(col("value"), schema_json)` in the `spark-avro` package; Databricks' `from_avro` can take a Schema Registry address directly ⚠️ VERIFY. Strip the 5-byte header when decoding Confluent-framed data without registry support (`substring(value, 6)` in SQL).
- **Kafka Connect**: `AvroConverter` + `schema.registry.url` makes sinks (S3, Snowflake, JDBC) create correctly typed tables.
- **Governance**: the registry doubles as a catalog of event contracts. Register schemas in CI (Ch 19) so incompatible changes fail the build, not production.

## Try it
1. Add `{"name": "rider_id", "type": ["null", "long"], "default": null}` as v3. Accepted? Now delete `coupon_code` as v4. Accepted under BACKWARD? Under FORWARD (change the check)?
2. Decode a v2 message with the v1 schema as the reader. What happens to `coupon_code`?
3. Encode 10,000 records as JSON and as Avro; compare total bytes, then compress both with gzip. Is the gap smaller?

## Key takeaways
- Kafka stores bytes; schemas + a registry turn them into an enforced contract.
- Messages carry a schema id; consumers fetch and cache schemas.
- BACKWARD (default): add fields with defaults, upgrade consumers first. Renames and type changes need a new topic or a migration.

Next: [09: Kafka Connect](09-kafka-connect.md)
