"""Lab 02: Cassandra architecture on a real 3-node cluster: the token ring, partition key -> token -> replicas,
clustering order inside a partition, upserts, and the write path (commit log, memtable, SSTables, compaction)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from datetime import datetime, timedelta  # noqa: E402
from common import WORK, nodetool, recreate_keyspace, rows, session  # noqa: E402

s = session()
print("== 1. The ring: 3 nodes, 16 tokens (vnodes) each ==")
print("\n".join(l for l in nodetool("status").splitlines() if l.startswith("UN") or l.startswith("--")))
ring = [l.split() for l in nodetool("ring").splitlines() if l.startswith("127.")]
print(f"    {len(ring)} token ranges in the ring; first five (node, token):")
for r in sorted(ring, key=lambda r: int(r[-1]))[:5]:
    print(f"      {r[0]:10s} {int(r[-1]):>22d}")
print("    Murmur3 tokens go from -2^63 to 2^63-1; each node owns the ranges ending at its tokens.")

print("\n== 2. Partition key -> token -> replicas (keyspace with replication_factor 2) ==")
recreate_keyspace(s, "foodrun_lab02", rf=2)
s.execute("""CREATE TABLE orders_by_customer (
               customer_id int, order_time timestamp, order_id int, restaurant text, amount decimal,
               PRIMARY KEY ((customer_id), order_time, order_id)
             ) WITH CLUSTERING ORDER BY (order_time DESC, order_id ASC)""")
ins = s.prepare("INSERT INTO orders_by_customer (customer_id, order_time, order_id, restaurant, amount) VALUES (?,?,?,?,?)")
t0 = datetime(2026, 3, 1, 12, 0)
oid = 1
for cust in range(1, 7):
    for k in range(4):
        s.execute(ins, (cust, t0 + timedelta(hours=k * 5 + cust), oid, ["Dosa Corner", "Biryani House", "Pizza Planet"][oid % 3], oid * 10.5))
        oid += 1
meta = s.cluster.metadata
for cust in range(1, 7):
    tok = s.execute("SELECT token(customer_id) FROM orders_by_customer WHERE customer_id = %s LIMIT 1", (cust,)).one()[0]
    reps = sorted(h.address for h in meta.get_replicas("foodrun_lab02", cust.to_bytes(4, "big", signed=True)))
    print(f"    customer_id={cust}  token={tok:>21d}  replicas={reps}")
print("    nodetool getendpoints foodrun_lab02 orders_by_customer 3 ->",
      nodetool("getendpoints", "foodrun_lab02", "orders_by_customer", "3").split())
print("    Every row of a partition lives together on the same RF nodes; different partitions spread over the ring.")

print("\n== 3. Inside a partition: rows sorted by the clustering key (order_time DESC) ==")
for r in rows(s.execute("SELECT order_time, order_id, restaurant FROM orders_by_customer WHERE customer_id = 2")):
    print(f"    {r[0]:%Y-%m-%d %H:%M}  order {r[1]:2d}  {r[2]}")
print("    range on the clustering key (one partition, contiguous slice):")
for r in rows(s.execute("SELECT order_time, order_id FROM orders_by_customer WHERE customer_id = 2 AND order_time >= %s",
                        (t0 + timedelta(hours=10),))):
    print(f"    {r[0]:%Y-%m-%d %H:%M}  order {r[1]}")

print("\n== 4. INSERT is an upsert; every cell has a write timestamp ==")
s.execute(ins, (2, t0 + timedelta(hours=2), 5, "Dosa Corner (renamed)", 99.0))
r = s.execute("SELECT restaurant, amount, writetime(restaurant) FROM orders_by_customer WHERE customer_id=2 AND order_time=%s AND order_id=5",
              (t0 + timedelta(hours=2),)).one()
print(f"    same primary key inserted again -> one row: {r[0]!r}, amount {r[1]}, writetime {r[2]} (microseconds)")
print(f"    rows in partition 2: {s.execute('SELECT count(*) FROM orders_by_customer WHERE customer_id=2').one()[0]} (still 4)")
print("    Conflicts are resolved per cell by timestamp: last write wins.")

print("\n== 5. Write path: commit log + memtable, flush to immutable SSTables, compaction merges them ==")
for batch in range(3):
    for k in range(5):
        s.execute(ins, (100 + batch, t0 + timedelta(minutes=k), 1000 + batch * 10 + k, "X", 1.0))
    for n in (1, 2, 3):
        nodetool("flush", "foodrun_lab02", "orders_by_customer", node=n)
def sstables():
    return {n: sorted(p.name for p in (WORK / f"node{n}" / "data" / "foodrun_lab02").glob("orders_by_customer-*/*-Data.db"))
            for n in (1, 2, 3)}


print(f"    SSTables per node after 3 write+flush rounds: { {n: len(v) for n, v in sstables().items()} }")
print(f"    e.g. node3: {sstables()[3]}  (a node gets a new SSTable only if it holds data from that round)")
for n in (1, 2, 3):
    nodetool("compact", "foodrun_lab02", "orders_by_customer", node=n)
print(f"    after nodetool compact: { {n: len(v) for n, v in sstables().items()} }")
st = [l.strip() for l in nodetool("tablestats", "foodrun_lab02.orders_by_customer").splitlines()
      if any(k in l for k in ["SSTable count", "Number of partitions", "Compacted partition maximum bytes", "Local write count"])]
print("    tablestats (node1):", "; ".join(st))
print("    Writes never read before writing and never update files in place: that's why Cassandra writes are fast.")
s.cluster.shutdown()
