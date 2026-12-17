"""Lab 03: consumer groups: partitions are shared out inside a group, every group gets everything, lag."""
import sys
import threading
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from confluent_kafka import TopicPartition  # noqa: E402
from common import cli, consumer, consume_all, delete_groups, producer, recreate_topic  # noqa: E402

T = "foodrun.orders.lab03"
recreate_topic(T, partitions=6, rf=3)
delete_groups("lab03-billing", "lab03-analytics", "lab03-rebalance")
p = producer(partitioner="murmur2_random")
print("== 0. A 6-partition topic ==")


def run_member(name, group, seen, assignments, stop_after, values=None, commit_on_revoke=True):
    c = consumer(group, **{"client.id": name})

    def on_revoke(cons, parts):
        assignments[name] = []
        if commit_on_revoke:       # hand partitions over with offsets committed -> the next owner doesn't redo work
            try:
                cons.commit(asynchronous=False)
            except Exception:
                pass

    c.subscribe([T], on_assign=lambda cons, parts: assignments.__setitem__(name, sorted(tp.partition for tp in parts)),
                on_revoke=on_revoke)
    t0 = time.time()
    while time.time() - t0 < stop_after:
        m = c.poll(0.2)
        if m is None or m.error():
            continue
        seen[name] += 1
        if values is not None:
            values.append(m.value())
        c.commit(message=m, asynchronous=False) if seen[name] % 50 == 0 else None
        time.sleep(0.005)          # pretend to do some work so the group shares the load
    try:
        c.commit(asynchronous=False)
    except Exception:
        pass                       # nothing new to commit
    c.close()                      # leaving the group triggers a rebalance for the others


print("\n== 1. Three members in ONE group split the 6 partitions; a fourth group reads everything on its own ==")
seen, assign = Counter(), {}
threads = [threading.Thread(target=run_member, args=(f"worker-{i}", "lab03-billing", seen, assign, 15)) for i in range(1, 4)]
for t in threads:
    t.start()
for _ in range(100):               # wait for the stable assignment with all three members
    if len(assign) == 3 and sorted(sum(assign.values(), [])) == list(range(6)) and all(assign.values()):
        break
    time.sleep(0.1)
snapshot = dict(assign)
for i in range(600):               # produce only once the group is stable, so the split is easy to see
    p.produce(T, key=f"order-{i}", value=f"event-{i}")
p.flush()
print("    group is stable; produced 600 events")
other = consumer("lab03-analytics")
other.subscribe([T])
analytics = consume_all(other, max_idle=3)
other.commit(asynchronous=False)
other.close()
for t in threads:
    t.join()
for name in sorted(snapshot):
    print(f"    group lab03-billing   {name}: partitions {snapshot[name]} -> {seen[name]} events")
print(f"    group lab03-billing   total {sum(seen.values())} events (each event processed by exactly one member)")
print(f"    group lab03-analytics 1 member: {len(analytics)} events (a separate group gets its own copy of the stream)")

print("\n== 2. A rebalance: a member leaves, its partitions move to the others ==")
seen2, assign2, vals = Counter(), {}, []
p2 = threading.Thread(target=run_member, args=("worker-A", "lab03-rebalance", seen2, assign2, 14, vals))
p3 = threading.Thread(target=run_member, args=("worker-B", "lab03-rebalance", seen2, assign2, 5, vals))   # leaves after 5 s
p2.start(); p3.start()
time.sleep(3)
print(f"    while both are in the group: {dict(sorted(assign2.items()))}")
p3.join()
time.sleep(4)
print(f"    after worker-B left:        {dict(sorted(assign2.items()))}")
print(f"    events per member: {dict(sorted(seen2.items()))} | total {len(vals)}, unique {len(set(vals))}, re-processed {len(vals) - len(set(vals))}")
print("    Nothing lost. Offsets are committed every 50 events and on every revoke, so few or no events are processed twice;")
print("    without the commit in on_revoke, everything since the last commit would be redone by the new owner (at-least-once).")
p2.join()

print("\n== 3. Lag = latest offset - committed offset, per partition ==")
for i in range(300):
    p.produce(T, key=f"late-{i}", value="new")
p.flush()
for line in cli("kafka-consumer-groups", "--bootstrap-server", "localhost:9092", "--describe", "--group", "lab03-analytics"):
    parts = line.split()
    if parts[0] in ("GROUP", "lab03-analytics"):
        print("    " + " ".join(f"{x:>14s}" for x in parts[:6]))
print("    300 new events arrived after the analytics group stopped: that's its lag. Lag growing over time = consumers too slow.")
