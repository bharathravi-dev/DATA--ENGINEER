"""Lab 07: partition keys and ordering guarantees.

1. key -> partition is a hash: Java clients use murmur2; librdkafka (confluent-kafka, Go, .NET) defaults to CRC32
   ("consistent_random"). Mixed clients must agree, or the same key lands in different partitions.
2. Per-key order is kept within a partition; there is no order across partitions.
3. Adding partitions remaps keys (ordering per key breaks across the change).
4. A hot key overloads one partition (skew, Ch 11).
"""
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluent_kafka.admin import NewPartitions  # noqa: E402
from common import admin, consumer, consume_all, deliver_report, delete_groups, producer, recreate_topic  # noqa: E402

T = "foodrun.order-events.lab07"
recreate_topic(T, partitions=6, rf=3)


def placement(partitioner, keys):
    res = []
    p = producer(partitioner=partitioner)
    for k in keys:
        p.produce(T, key=k, value="x", on_delivery=deliver_report(res))
    p.flush()
    return {r[3].decode(): r[1] for r in res}


keys = [f"order-{i}" for i in range(1, 9)]
print("== 1. Same keys, two hash functions ==")
m = placement("murmur2_random", keys)
c = placement("consistent_random", keys)
for k in keys:
    print(f"    {k:9s} murmur2 (Java default) -> p{m[k]}   crc32 (librdkafka default) -> p{c[k]}" + ("" if m[k] == c[k] else "   <- differs"))
print("    Set partitioner=murmur2_random in non-Java producers that share topics with Java ones.")

print("\n== 2. Per-key ordering: each order's status events stay in order ==")
recreate_topic(T, partitions=6, rf=3)
p = producer(partitioner="murmur2_random", **{"enable.idempotence": True})
statuses = ["CREATED", "ACCEPTED", "PICKED_UP", "DELIVERED"]
for step in statuses:                       # interleave: all orders' CREATED, then all ACCEPTED, ...
    for i in range(1, 41):
        p.produce(T, key=f"order-{i}", value=step)
p.flush()
delete_groups("lab07")
cons = consumer("lab07")
cons.subscribe([T])
per_key = defaultdict(list)
arrival_partitions = []
for msg in consume_all(cons):
    per_key[msg.key().decode()].append(msg.value().decode())
    arrival_partitions.append(msg.partition())
cons.close()
in_order = sum(1 for v in per_key.values() if v == statuses)
print(f"    {len(per_key)} orders; events of each order in the right sequence: {in_order}/{len(per_key)}")
print(f"    across partitions there is no global order: arrivals come in per-partition batches {arrival_partitions[:12]}...")
print("    (order-1's DELIVERED may be read before order-2's CREATED; that's fine, they're different keys)")
print("    Ordering needs: same key, same partition, and a producer that can't reorder on retry (idempotence or max.in.flight=1).")

print("\n== 3. Adding partitions moves keys ==")
before = placement("murmur2_random", keys)
a = admin()
a.create_partitions([NewPartitions(T, 8)])[T].result()
time.sleep(2)
after = placement("murmur2_random", keys)
moved = [k for k in keys if before[k] != after[k]]
print(f"    6 -> 8 partitions: {len(moved)}/{len(keys)} keys now go to a different partition: {moved}")
print("    New events for a moved key can be consumed before its older events in the old partition. Choose the partition")
print("    count up front (with headroom), or migrate to a new topic when ordering matters.")

print("\n== 4. A hot key = a hot partition ==")
T = "foodrun.order-events-hot.lab07"
recreate_topic(T, partitions=6, rf=3)
res = []
p = producer(partitioner="murmur2_random")
for i in range(6000):
    key = "restaurant-1" if i % 2 == 0 else f"restaurant-{i % 500}"     # half of all events from one restaurant
    p.produce(T, key=key, value="order", on_delivery=deliver_report(res))
p.flush()
counts = Counter(r[1] for r in res)
print(f"    events per partition: {dict(sorted(counts.items()))}")
print("    One consumer handles the hot partition alone: it lags while others idle. Fixes: a better key (order_id instead of")
print("    restaurant_id if per-restaurant order isn't needed), or a composite key (restaurant_id + bucket) with the trade-off")
print("    that per-restaurant ordering is lost.")
