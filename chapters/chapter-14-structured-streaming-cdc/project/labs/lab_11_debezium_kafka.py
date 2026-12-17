"""Lab 11: log-based CDC events on Kafka, in Debezium's envelope format.

SQLite triggers stand in for the Postgres WAL; publish_debezium() plays the Debezium connector: one event per
change, keyed by primary key (so all changes of a row go to one partition, in order), plus a tombstone after a delete.
The real connector config is in cdc/debezium-postgres.json (⚠️ NOT RUN here: needs Postgres + Kafka Connect).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluent_kafka import Consumer  # noqa: E402
from common import BOOTSTRAP, WORK, recreate_topic  # noqa: E402
from pipeline.cdc import SourceDB, publish_debezium  # noqa: E402

T = "foodrun.cdc.restaurants.lab14"
recreate_topic(T, partitions=3, config={"cleanup.policy": "compact"})
WORK.mkdir(exist_ok=True)
db = SourceDB(WORK / "lab11_source.db")
db.insert(1, "Dosa Corner", "Pune", 4.1)
db.insert(2, "Biryani House", "Chennai", 4.4)
db.insert(3, "Pizza Planet", "Mumbai", 3.9)
db.update(1, rating=4.5)
db.update(2, city="Bengaluru")
db.delete(3)
events = db.debezium_events()
publish_debezium(T, events)
print(f"== {len(events)} changes in the source log -> published to {T} (+1 tombstone for the delete) ==")

print("\n== one full envelope (the update of restaurant 1) ==")
print(json.dumps(events[3]["value"], indent=2))

c = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": "lab11-reader", "auto.offset.reset": "earliest",
              "enable.auto.commit": False, "log_level": 2})
c.subscribe([T])
msgs, idle = [], 0
while idle < 5:
    m = c.poll(1.0)
    if m is None:
        idle += (1 if msgs else 0.25)
        continue
    if m.error():
        continue
    msgs.append(m)
    idle = 0
c.close()

print("\n== what a consumer sees, per partition (order is guaranteed only inside a partition) ==")
for m in sorted(msgs, key=lambda m: (m.partition(), m.offset())):
    v = json.loads(m.value()) if m.value() is not None else None
    desc = "TOMBSTONE (value=null)" if v is None else f"op={v['op']} lsn={v['source']['lsn']} after={v['after'] and v['after']['rating']}"
    print(f"    p{m.partition()} off {m.offset()} key={m.key().decode()}  {desc}")
parts = {}
for m in msgs:
    parts.setdefault(m.key().decode(), set()).add(m.partition())
print(f"\n    every key lives in exactly one partition: {all(len(p) == 1 for p in parts.values())}")

print("\n== op codes ==")
for op, meaning in [("c", "create (insert)"), ("u", "update: before + after"), ("d", "delete: before only, after=null"),
                    ("r", "read: a row from the initial snapshot")]:
    print(f"    {op} = {meaning}")
print("    The tombstone after a delete lets log compaction drop the key entirely once compaction runs.")
