"""Lab 04: replication, leaders, ISR and acks, by stopping brokers of the local 3-node cluster.

Topic: replication factor 3, min.insync.replicas 2.
  all 3 up      -> acks=all works
  1 broker down -> leaders move, ISR shrinks to 2, acks=all still works (2 >= min.insync)
  2 down        -> ISR 1 < 2: acks=all is REJECTED (the broker answers NOT_ENOUGH_REPLICAS, the client retries until
                   message.timeout.ms and reports _MSG_TIMED_OUT); acks=1 is still accepted (one copy only: durability risk)
                   Also: 2 of 3 KRaft controllers are down, so the metadata quorum is lost (no topic changes, no elections).
  restart       -> followers catch up and rejoin the ISR
The lab restarts the stopped brokers at the end.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import consumer, consume_all, deliver_report, describe, producer, recreate_topic, start_cluster, stop_node  # noqa: E402

T = "foodrun.payments.lab04"
recreate_topic(T, partitions=3, rf=3, config={"min.insync.replicas": "2"})


def show(label):
    print(f"    {label}")
    for pid, leader, replicas, isr in describe(T):
        print(f"      partition {pid}: leader {leader:2d} replicas {replicas} isr {isr}")


def send(acks, n=5, label=""):
    res = []
    p = producer(**{"acks": acks, "message.timeout.ms": 6000, "bootstrap.servers": "localhost:9092"})
    for i in range(n):
        p.produce(T, key=f"pay-{i}", value=f"{label}-{i}", on_delivery=deliver_report(res))
    p.flush(15)
    ok = sum(1 for r in res if r[0] is None)
    errs = {r[0].name() for r in res if r[0] is not None}
    print(f"    acks={acks:>3s}: {ok}/{n} delivered" + (f", errors: {sorted(errs)}" if errs else ""))
    return ok


print("== 1. All three brokers up ==")
show("metadata:")
send("all", label="healthy")

print("\n== 2. Stop broker 3 ==")
stop_node(3)
time.sleep(8)
show("metadata (broker 3 gone from every ISR, its leaderships moved):")
send("all", label="one-down")

print("\n== 3. Stop broker 2 as well: only broker 1 is left ==")
stop_node(2)
time.sleep(8)
show("metadata:")
send("all", label="two-down")
send("1", label="two-down-acks1")
print("    acks=all refuses writes it can't replicate to min.insync.replicas brokers; acks=1 accepts them on one copy only.")
print("    (With 2 of 3 controllers down the KRaft quorum is lost too: existing leaders keep serving, but no new elections.)")

print("\n== 4. Restart brokers 2 and 3 ==")
print("    " + start_cluster())
for _ in range(30):
    if all(len(isr) == 3 for _, _, _, isr in describe(T)):
        break
    time.sleep(2)
show("metadata (followers caught up and rejoined the ISR; leadership returns to preferred replicas later, automatically):")
send("all", label="recovered")

c = consumer("lab04-check")
msgs = consume_all(c.subscribe([T]) or c, max_idle=3)
c.close()
print(f"\n    messages in the topic: {len(msgs)} (5 healthy + 5 one-down + 5 acks=1 + 5 recovered; the acks=all two-down batch was rejected)")
