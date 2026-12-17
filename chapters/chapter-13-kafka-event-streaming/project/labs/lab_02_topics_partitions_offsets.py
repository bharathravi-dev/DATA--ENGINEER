"""Lab 02: topics, partitions and offsets on a real 3-broker cluster."""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluent_kafka import TopicPartition  # noqa: E402
from common import cli, consumer, consume_all, deliver_report, describe, producer, recreate_topic, watermarks  # noqa: E402

T = "foodrun.orders.lab02"
recreate_topic(T, partitions=3, rf=3)

print("== 1. The topic as the cluster sees it (kafka-topics.sh --describe) ==")
for line in cli("kafka-topics", "--bootstrap-server", "localhost:9092", "--describe", "--topic", T):
    print("    " + line.replace("\t", "  ").strip()[:120])

print("\n== 2. Produce 9 events WITH keys (restaurant id): same key -> same partition, offsets count up per partition ==")
res = []
p = producer(partitioner="murmur2_random")   # same key->partition mapping as Java clients (lesson 07)
for i, rest in enumerate(["r1", "r2", "r3", "r1", "r1", "r2", "r4", "r5", "r1"]):
    p.produce(T, key=rest, value=f"order-{i+1}", on_delivery=deliver_report(res))
p.flush()
for err, part, off, key, val in sorted(res, key=lambda r: int(r[4].decode().split("-")[1])):
    print(f"    {val.decode():8s} key={key.decode():3s} -> partition {part} offset {off}")

print("\n== 3. Produce 9 events WITHOUT keys: spread over partitions (sticky per batch), no per-key ordering ==")
res2 = []
for i in range(9):
    p.produce(T, value=f"anon-{i+1}", on_delivery=deliver_report(res2))
    p.flush()        # flush each one so each is its own batch (otherwise all 9 often land in one partition)
print("    partitions used:", [r[1] for r in res2])

print("\n== 4. Low / high watermarks per partition (log start offset, next offset to be written) ==")
for part, (lo, hi) in watermarks(T, 3).items():
    print(f"    partition {part}: low={lo} high={hi} -> {hi - lo} messages")

print("\n== 5. Reading: order is guaranteed only WITHIN a partition ==")
c = consumer("lab02-reader")
c.subscribe([T])
by_part = defaultdict(list)
msgs = consume_all(c)
for m in msgs:
    by_part[m.partition()].append(f"{m.offset()}:{m.value().decode()}")
print(f"    read {len(msgs)} messages; arrival order of partitions: {[m.partition() for m in msgs][:18]}")
for part in sorted(by_part):
    print(f"    partition {part}: {by_part[part]}")
c.close()

print("\n== 6. Offsets are just positions: seek back and re-read (Kafka keeps data after it's read) ==")
c = consumer("lab02-seeker")
r1_part = next(r[1] for r in res if r[3] == b"r1")
tp = TopicPartition(T, r1_part, 1)          # partition of key r1, from offset 1
c.assign([tp])
again = consume_all(c, max_idle=2)
print(f"    re-read partition {tp.partition} (key r1's partition) from offset 1: {[(m.offset(), m.key().decode() if m.key() else None, m.value().decode()) for m in again]}")
c.close()
print(f"\n    leaders per partition: {[(pid, leader) for pid, leader, _, _ in describe(T)]}  (spread across brokers 1-3)")
