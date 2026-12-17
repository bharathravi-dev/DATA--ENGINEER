"""Lab 10: KRaft: Kafka's own metadata quorum (no ZooKeeper since Kafka 4.0).

Shows the controller quorum, then stops the active controller and watches a new one get elected.
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import cli, recreate_topic, start_cluster, stop_node  # noqa: E402


def status():
    out = cli("kafka-metadata-quorum", "--bootstrap-server", "localhost:9092,localhost:9093,localhost:9094", "describe", "--status")
    return {l.split(":", 1)[0].strip(): l.split(":", 1)[1].strip() for l in out if ":" in l}


def replication():
    return cli("kafka-metadata-quorum", "--bootstrap-server", "localhost:9092,localhost:9093,localhost:9094", "describe", "--replication")


print("== 1. The metadata quorum (kafka-metadata-quorum.sh describe --status) ==")
s = status()
for k in ["ClusterId", "LeaderId", "LeaderEpoch", "HighWatermark", "MaxFollowerLag"]:
    print(f"    {k:15s} {s.get(k)}")
voters = re.findall(r'"id": (\d+)', s.get("CurrentVoters", ""))
print(f"    voters          {voters}  (3 controllers: the quorum survives 1 failure; 5 would survive 2)")

print("\n== 2. Every controller replicates the metadata log (describe --replication) ==")
for line in replication():
    print("    " + re.sub(r"\s+", "  ", line)[:110])

leader = int(s["LeaderId"])
print(f"\n== 3. Stop the active controller (node {leader}) ==")
stop_node(leader)
new = None
for _ in range(30):
    time.sleep(2)
    try:
        st = status()
        if st.get("LeaderId") and int(st["LeaderId"]) not in (leader, -1):
            new = st
            break
    except Exception:
        pass
print(f"    new leader: node {new['LeaderId']}, epoch {s['LeaderEpoch']} -> {new['LeaderEpoch']}" if new else "    no new leader seen")
recreate_topic("foodrun.kraft-check.lab10", partitions=3, rf=2)
print("    creating a topic still works (metadata changes need a quorum: 2 of 3 controllers)")

print("\n== 4. Restart it: it rejoins as a follower and catches up ==")
print("    " + start_cluster())
time.sleep(3)
s2 = status()
print(f"    leader stays node {s2['LeaderId']}; MaxFollowerLag {s2['MaxFollowerLag']}")
print("\n    In ZooKeeper days metadata lived in a separate ZooKeeper ensemble and the controller loaded it on failover")
print("    (slow with many partitions). KRaft keeps metadata in a replicated log inside Kafka: one system to run,")
print("    faster failover, millions of partitions. Kafka 4.0 removed ZooKeeper mode completely.")
