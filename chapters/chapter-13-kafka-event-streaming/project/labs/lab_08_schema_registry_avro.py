"""Lab 08: schemas for Kafka messages: Avro, a schema registry and compatibility rules.

A real Schema Registry (Confluent, Apicurio, AWS Glue Schema Registry) is a separate service. To keep this
runnable with only Kafka, the lab uses a tiny in-memory registry that does the same three jobs:
  - stores schema versions per subject and gives each schema an id
  - checks a new version is BACKWARD compatible before accepting it
  - lets consumers fetch a schema by the id embedded in each message
The wire format is the real Confluent one: magic byte 0 + 4-byte schema id + Avro binary.
"""
import io
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fastavro  # noqa: E402
from common import consumer, consume_all, delete_groups, producer, recreate_topic  # noqa: E402


class TinyRegistry:
    def __init__(self):
        self.by_id, self.subjects = {}, {}

    def register(self, subject, schema):
        versions = self.subjects.setdefault(subject, [])
        if versions:
            problems = backward_problems(self.by_id[versions[-1]], schema)
            if problems:
                raise ValueError(f"incompatible with v{len(versions)}: {problems}")
        sid = len(self.by_id) + 1
        self.by_id[sid] = schema
        versions.append(sid)
        return sid


def backward_problems(old, new):
    """BACKWARD = consumers using the NEW schema can read data written with the OLD one."""
    old_f = {f["name"]: f for f in old["fields"]}
    probs = []
    for f in new["fields"]:
        if f["name"] not in old_f and "default" not in f:
            probs.append(f"new field '{f['name']}' has no default")
        elif f["name"] in old_f and old_f[f["name"]]["type"] != f["type"]:
            if not (old_f[f["name"]]["type"] == "int" and f["type"] in ("long", "float", "double")):   # allowed promotions
                probs.append(f"field '{f['name']}' changed type {old_f[f['name']]['type']} -> {f['type']}")
    return probs


def encode(schema_id, schema, record):
    buf = io.BytesIO()
    buf.write(struct.pack(">bI", 0, schema_id))
    fastavro.schemaless_writer(buf, fastavro.parse_schema(schema), record)
    return buf.getvalue()


def decode(registry, data, reader_schema=None):
    magic, sid = struct.unpack(">bI", data[:5])
    writer = fastavro.parse_schema(registry.by_id[sid])
    reader = fastavro.parse_schema(reader_schema) if reader_schema else writer
    return sid, fastavro.schemaless_reader(io.BytesIO(data[5:]), writer, reader)


V1 = {"type": "record", "name": "OrderPlaced", "namespace": "foodrun", "fields": [
    {"name": "order_id", "type": "long"}, {"name": "restaurant_id", "type": "int"},
    {"name": "total_amount", "type": "double"}, {"name": "city", "type": "string"}]}
V2 = {**V1, "fields": V1["fields"] + [{"name": "coupon_code", "type": ["null", "string"], "default": None}]}
V3_BAD = {**V1, "fields": V1["fields"] + [{"name": "delivery_fee", "type": "double"}]}
V3_BAD2 = {**V1, "fields": [f if f["name"] != "city" else {"name": "city", "type": "int"} for f in V1["fields"]]}

reg = TinyRegistry()
SUBJECT = "foodrun.orders.lab08-value"      # Confluent's default naming: <topic>-value
print("== 1. Register v1, then evolve ==")
id1 = reg.register(SUBJECT, V1)
print(f"    v1 registered with id {id1}")
id2 = reg.register(SUBJECT, V2)
print(f"    v2 (+ optional coupon_code with default null) accepted, id {id2}")
for name, bad in [("v3 (+ delivery_fee without default)", V3_BAD), ("v3 (city string -> int)", V3_BAD2)]:
    try:
        reg.register(SUBJECT, bad)
    except ValueError as e:
        print(f"    {name} REJECTED: {e}")

print("\n== 2. Size: Avro binary vs JSON for the same record ==")
rec = {"order_id": 1234567, "restaurant_id": 42, "total_amount": 349.5, "city": "Bengaluru"}
avro_bytes = encode(id1, V1, rec)
json_bytes = json.dumps(rec).encode()
print(f"    JSON {len(json_bytes)} bytes vs Avro {len(avro_bytes)} bytes (5 of them are the header); field names aren't repeated in Avro")
print(f"    header bytes: {avro_bytes[:5].hex(' ')} -> magic 0, schema id {id1}")

print("\n== 3. Through Kafka: old and new producers write, a v2 consumer reads both ==")
T = "foodrun.orders.lab08"
recreate_topic(T, partitions=1, rf=3)
p = producer()
p.produce(T, key="1", value=encode(id1, V1, rec))
p.produce(T, key="2", value=encode(id2, V2, {**rec, "order_id": 1234568, "coupon_code": "FIRST50"}))
p.flush()
delete_groups("lab08")
c = consumer("lab08")
c.subscribe([T])
for m in consume_all(c, max_idle=2):
    sid, obj = decode(reg, m.value(), reader_schema=V2)
    print(f"    written with schema id {sid}, read as v2: {obj}")
c.close()
print("    The v1 message gets coupon_code=None from the default: that's what BACKWARD compatibility buys.")
print("\n    Compatibility modes: BACKWARD (default; upgrade consumers first), FORWARD (upgrade producers first),")
print("    FULL (both), *_TRANSITIVE (against all versions, not just the last), NONE.")
