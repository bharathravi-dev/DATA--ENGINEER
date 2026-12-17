"""Lab 06: at-most-once, at-least-once, exactly-once.

Part 1 simulates a consumer that crashes after processing some messages, with offsets committed before vs after
processing. Part 2 shows the idempotent producer. Part 3 uses Kafka transactions: an aborted transaction is
invisible to read_committed consumers, and consume-transform-produce commits input offsets and output records
atomically (exactly-once inside Kafka).
"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluent_kafka import TopicPartition  # noqa: E402
from common import consumer, consume_all, delete_groups, producer, recreate_topic  # noqa: E402

T = "foodrun.orders.lab06"
recreate_topic(T, partitions=1, rf=3)
p = producer()
for i in range(20):
    p.produce(T, key=f"o{i}", value=f"order-{i}")
p.flush()


def run(group, commit_before, crash_at=None):
    """Process messages one by one; 'crash' (stop without further commits) at message crash_at."""
    c = consumer(group)
    c.subscribe([T])
    processed = []
    for m in consume_all(c, max_idle=2):
        if commit_before:
            c.commit(message=m, asynchronous=False)      # at-most-once: commit first
        if crash_at is not None and len(processed) == crash_at:
            c.close()                                    # crash before this message is processed
            return processed
        processed.append(m.value().decode())             # "process" = e.g. write to a database
        if not commit_before and len(processed) % 5 == 0:
            c.commit(message=m, asynchronous=False)      # at-least-once: commit after processing (every 5)
    c.close()
    return processed


print("== 1. Crash after 12 messages, then restart ==")
for name, before in [("at-most-once (commit, then process)", True), ("at-least-once (process, then commit every 5)", False)]:
    g = "lab06-" + ("amo" if before else "alo")
    delete_groups(g)
    first = run(g, before, crash_at=12)
    second = run(g, before)
    allp = first + second
    print(f"    {name}")
    print(f"      first run processed {len(first)}, after restart {len(second)} -> total {len(allp)}, unique {len(set(allp))}, "
          f"missing {20 - len(set(allp))}, duplicates {len(allp) - len(set(allp))}")
print("    At-most-once loses the message that was committed but never processed; at-least-once re-processes")
print("    everything since the last commit. Real pipelines choose at-least-once + idempotent processing (upsert by key).")

print("\n== 2. Idempotent producer: retries can't create duplicates or reorder ==")
ip = producer(**{"enable.idempotence": True})
print("    enable.idempotence=true implies acks=all, retries, max.in.flight<=5; the broker drops re-sent batches")
print("    using (producer id, sequence number). librdkafka's default is false; Java's is true since Kafka 3.0.")
for i in range(3):
    ip.produce(T, key="idem", value=f"idempotent-{i}")
ip.flush()
print("    produced 3 messages with an idempotent producer: OK")

print("\n== 3. Transactions: aborted writes are invisible to read_committed consumers ==")
OUT = "foodrun.orders-enriched.lab06"
recreate_topic(OUT, partitions=1, rf=3)
tp = producer(**{"transactional.id": f"lab06-{uuid.uuid4().hex[:6]}"})
tp.init_transactions()
tp.begin_transaction()
for i in range(3):
    tp.produce(OUT, key=f"c{i}", value=f"committed-{i}")
tp.commit_transaction()
tp.begin_transaction()
for i in range(3):
    tp.produce(OUT, key=f"a{i}", value=f"aborted-{i}")
tp.flush()
tp.abort_transaction()
for level in ["read_committed", "read_uncommitted"]:
    g = f"lab06-{level}"
    delete_groups(g)
    c = consumer(g, **{"isolation.level": level})
    c.subscribe([OUT])
    vals = [m.value().decode() for m in consume_all(c, max_idle=2)]
    c.close()
    print(f"    {level:16s} sees {vals}")

print("\n== 4. Exactly-once consume-transform-produce: output records + input offsets in ONE transaction ==")
OUT2 = "foodrun.orders-gst.lab06"
recreate_topic(OUT2, partitions=1, rf=3)
G = "lab06-eos"
delete_groups(G)


def eos_run(crash_after=None):
    c = consumer(G, **{"isolation.level": "read_committed"})
    c.subscribe([T])
    txp = producer(**{"transactional.id": "lab06-eos-app"})    # same id across restarts: fences zombie instances
    txp.init_transactions()
    n = 0
    msgs = consume_all(c, max_idle=2)
    for start in range(0, len(msgs), 5):
        batch = msgs[start:start + 5]
        txp.begin_transaction()
        for m in batch:
            txp.produce(OUT2, key=m.key(), value=m.value().decode().upper() + "+GST")
        if crash_after is not None and n + len(batch) > crash_after:
            txp.abort_transaction()          # crash mid-batch: nothing of this batch becomes visible
            c.close()
            return n
        last = {}
        for m in batch:
            last[m.partition()] = m.offset() + 1           # commit = next offset to read, for THIS batch only
        txp.send_offsets_to_transaction([TopicPartition(T, part, off) for part, off in last.items()], c.consumer_group_metadata())
        txp.commit_transaction()
        n += len(batch)
    c.close()
    return n


a = eos_run(crash_after=12)
b = eos_run()
c = consumer("lab06-eos-check", **{"isolation.level": "read_committed"})
delete_groups("lab06-eos-check")
c.subscribe([OUT2])
out = [m.value().decode() for m in consume_all(c, max_idle=2)]
c.close()
print(f"    run 1 committed {a} then crashed, run 2 committed {b}: output has {len(out)} records, {len(set(out))} unique")
print(f"    first/last: {out[0]} ... {out[-1]}")
print("    Exactly-once holds inside Kafka (Kafka in -> Kafka out). Writing to an external system needs idempotent")
print("    writes or storing offsets together with the results (mini project).")
