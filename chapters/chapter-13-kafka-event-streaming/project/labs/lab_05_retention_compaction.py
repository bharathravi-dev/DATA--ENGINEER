"""Lab 05: retention (delete old data by time) and log compaction (keep the latest value per key).

Settings are tiny (seconds, small segments) so you can watch it happen; production uses days and GBs.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import consumer, consume_all, delete_groups, producer, recreate_topic, watermarks  # noqa: E402

print("== 1. Time-based retention: retention.ms=8000, segments roll every 2 s ==")
T1 = "foodrun.clicks.lab05"
recreate_topic(T1, partitions=1, rf=3, config={"retention.ms": "8000", "segment.ms": "2000", "segment.bytes": "1048576"})
p = producer()
for i in range(50):
    p.produce(T1, value=f"click-{i}")
p.flush()
print(f"    after producing 50: watermarks {watermarks(T1, 1)[0]}")
time.sleep(4)
p.produce(T1, value="click-late"); p.flush()   # a new segment, so the old one is closed and can be deleted
for wait in [10, 10, 10]:
    time.sleep(wait)
    lo, hi = watermarks(T1, 1)[0]
    print(f"    +{wait}s: low={lo} high={hi}  ({hi - lo} messages still readable)")
    if lo > 0:
        break
print("    Old segments are deleted whole once all their messages are older than retention.ms. Offsets never restart:")
print("    the log start offset (low watermark) just moves forward. Consumers that were behind it lose that data.")

print("\n== 2. Log compaction: cleanup.policy=compact keeps the LATEST value for each key ==")
T2 = "foodrun.restaurant-status.lab05"
recreate_topic(T2, partitions=1, rf=3, config={"cleanup.policy": "compact", "segment.ms": "1000", "min.cleanable.dirty.ratio": "0.01",
                                               "delete.retention.ms": "1000", "min.compaction.lag.ms": "0"})
updates = [("r1", "OPEN"), ("r2", "OPEN"), ("r1", "BUSY"), ("r3", "OPEN"), ("r2", "CLOSED"), ("r1", "OPEN"), ("r3", None)]   # None = tombstone
for k, v in updates:
    p.produce(T2, key=k, value=v)
    p.flush()
    time.sleep(0.3)
print(f"    produced {len(updates)} updates: {updates}")
time.sleep(3)
for i in range(20):                     # keep writing a filler key so segments roll and the cleaner has work
    p.produce(T2, key="filler", value=str(i)); p.flush(); time.sleep(0.5)


def read_all(group):
    delete_groups(group)
    c = consumer(group)
    c.subscribe([T2])
    msgs = [(m.offset(), m.key().decode(), m.value().decode() if m.value() is not None else None) for m in consume_all(c, max_idle=3)]
    c.close()
    return [x for x in msgs if x[1] != "filler"], len(msgs)


for attempt in range(6):
    real, total = read_all("lab05-compaction")
    if len(real) < len(updates):
        break
    time.sleep(5)
print(f"    after compaction, non-filler records: {real}")
print(f"    (total records incl. filler: {total}; the newest segment is never compacted, so the latest filler values stay)")
latest = {}
for _, k, v in real:
    latest[k] = v
print(f"    a consumer rebuilding state from offset 0 gets: { {k: v for k, v in latest.items() if v is not None} }")
print("    r3's tombstone (value null) deletes the key; tombstones themselves are removed after delete.retention.ms.")
print("    Offsets of surviving records are unchanged, so there are gaps. This is how __consumer_offsets and changelog topics work.")
