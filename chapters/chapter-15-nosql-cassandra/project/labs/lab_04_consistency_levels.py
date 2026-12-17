"""Lab 04: tunable consistency on a 3-node cluster (replication_factor 3).

1. Which consistency levels still work with 0, 1 and 2 nodes down
2. A stale read: a write at ONE while a replica is down (hinted handoff disabled), then reads at ONE vs QUORUM
3. Read repair: the QUORUM read fixed the stale replica
4. Lightweight transactions (IF NOT EXISTS / IF condition): linearizable compare-and-set with Paxos
Needs: ./cassandra/start_cluster.sh 3
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cassandra import ConsistencyLevel as CL, Unavailable, WriteTimeout, ReadTimeout  # noqa: E402
from cassandra.cluster import NoHostAvailable  # noqa: E402
from cassandra.query import SimpleStatement  # noqa: E402
from common import nodetool, recreate_keyspace, session, start_nodes, stop_node, up_nodes, wait_all_up  # noqa: E402

if len(up_nodes()) < 3:
    sys.exit("needs 3 nodes: ./cassandra/start_cluster.sh 3")
s = session()
recreate_keyspace(s, "foodrun_lab04", rf=3)
s.execute("CREATE TABLE wallet (customer_id int PRIMARY KEY, balance int, note text)")
s.execute("CREATE TABLE coupons (code text PRIMARY KEY, owner int, uses_left int)")
LEVELS = [("ONE", CL.ONE), ("TWO", CL.TWO), ("QUORUM", CL.QUORUM), ("ALL", CL.ALL)]


def why(e):
    if isinstance(e, NoHostAvailable):          # the driver wraps the coordinator's answer
        inner = list(e.errors.values())
        return type(inner[0]).__name__ if inner else "NoHostAvailable"
    return type(e).__name__


def try_levels(label):
    res = []
    for name, cl in LEVELS:
        try:
            s.execute(SimpleStatement("INSERT INTO wallet (customer_id, balance) VALUES (1, 100)", consistency_level=cl))
            w = "ok"
        except (Unavailable, WriteTimeout, NoHostAvailable) as e:
            w = why(e)
        try:
            s.execute(SimpleStatement("SELECT balance FROM wallet WHERE customer_id = 1", consistency_level=cl))
            r = "ok"
        except (Unavailable, ReadTimeout, NoHostAvailable) as e:
            r = why(e)
        res.append(f"{name}: write {w}, read {r}")
    print(f"  {label}")
    for x in res:
        print(f"    {x}")


print("== 1. Consistency levels vs nodes down (RF = 3, QUORUM = 2) ==")
try_levels("3 of 3 nodes up")
stop_node(3)
time.sleep(5)
try_levels("2 of 3 up (node 3 stopped)")
stop_node(2)
time.sleep(5)
try_levels("1 of 3 up (nodes 2 and 3 stopped)")
print("  Unavailable = the coordinator knows too few replicas are alive and refuses before trying.")

print("\n== 2. A stale read ==")
s.cluster.shutdown()
start_nodes(3)
s = session(keyspace="foodrun_lab04")
wait_all_up(s, 3)
for n in (1, 2, 3):
    nodetool("disablehandoff", node=n)        # so nobody stores hints for a down node
q = "SELECT balance, note FROM wallet WHERE customer_id = 7"
s.execute(SimpleStatement("INSERT INTO wallet (customer_id, balance, note) VALUES (7, 800, 'v1')", consistency_level=CL.ALL))
print("  all 3 up: balance 800 written at ALL")
stop_node(3)
s.execute(SimpleStatement("UPDATE wallet SET balance = 950, note = 'v2' WHERE customer_id = 7", consistency_level=CL.ONE))
print("  node 3 down: UPDATE balance = 950 at ONE (nodes 1 and 2 get it; hints off, so node 3 never will)")
s.cluster.shutdown()
start_nodes(3)
stop_node(1)
stop_node(2)
only3 = session(keyspace="foodrun_lab04", pin="127.0.0.3")
r = only3.execute(SimpleStatement(q, consistency_level=CL.ONE)).one()
print(f"  node 3 back, nodes 1 and 2 down: read at ONE -> balance={r.balance} note={r.note!r}   STALE")
only3.cluster.shutdown()

start_nodes(3)
pinned = session(keyspace="foodrun_lab04", pin="127.0.0.3")
wait_all_up(pinned, 3)
r = pinned.execute(SimpleStatement(q, consistency_level=CL.QUORUM)).one()
print(f"  all up, read at QUORUM via node 3 -> balance={r.balance} note={r.note!r}   newest timestamp wins")
print("  (W=ONE + R=QUORUM = 3, not > RF 3: not guaranteed in general. It worked because the ONE write still went to")
print("   every LIVE replica (1 and 2), so any 2 replicas include one with v2. If the write had reached only one node, a")
print("   QUORUM read of node 3 + the other could return v1.")
print("   QUORUM writes + QUORUM reads (2 + 2 > 3) always overlap in at least one replica: strong consistency.)")
pinned.cluster.shutdown()

print("\n== 3. Read repair ==")
stop_node(1)
stop_node(2)
only3 = session(keyspace="foodrun_lab04", pin="127.0.0.3")
r = only3.execute(SimpleStatement(q, consistency_level=CL.ONE)).one()
print(f"  nodes 1 and 2 down again, read at ONE from node 3 -> balance={r.balance} note={r.note!r}")
print("  The QUORUM read saw the replicas disagree and wrote the newest value back to node 3 before answering")
print("  (blocking read repair). Full repair of everything: nodetool repair, run regularly (within gc_grace_seconds).")
only3.cluster.shutdown()
start_nodes(3)
s = session(keyspace="foodrun_lab04")
wait_all_up(s, 3)
print("\n== 4. Lightweight transactions (Paxos) ==")
r1 = s.execute("INSERT INTO coupons (code, owner, uses_left) VALUES ('WELCOME50', 1, 1) IF NOT EXISTS").one()
r2 = s.execute("INSERT INTO coupons (code, owner, uses_left) VALUES ('WELCOME50', 2, 1) IF NOT EXISTS").one()
print(f"  customer 1 claims WELCOME50: applied={r1[0]}; customer 2 tries the same: applied={r2[0]}, existing owner={r2.owner}")
u1 = s.execute("UPDATE coupons SET uses_left = 0 WHERE code = 'WELCOME50' IF uses_left = 1").one()
u2 = s.execute("UPDATE coupons SET uses_left = 0 WHERE code = 'WELCOME50' IF uses_left = 1").one()
print(f"  redeem (IF uses_left = 1): first applied={u1[0]}, second applied={u2[0]} (uses_left now {u2.uses_left})")
t = time.time()
for i in range(50):
    s.execute("UPDATE wallet SET balance = %s WHERE customer_id = 9", (i,))
plain = (time.time() - t) / 50 * 1000
t = time.time()
for i in range(50):
    s.execute("UPDATE wallet SET balance = %s WHERE customer_id = 9 IF EXISTS", (i,))
lwt = (time.time() - t) / 50 * 1000
print(f"  latency: plain write {plain:.1f} ms vs LWT {lwt:.1f} ms (Paxos needs ~4 round trips): use only where you need it")
for n in (1, 2, 3):
    nodetool("enablehandoff", node=n)
s.cluster.shutdown()
