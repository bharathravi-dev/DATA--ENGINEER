"""Scenario: some orders show 'picked_up' although they were delivered. CDC events arrived out of order
and the upsert applied them in arrival order. Fix: apply by source sequence (LSN), never older over newer."""
import random

rnd = random.Random(23)
events = []
for oid in range(1, 2001):
    lsn = oid * 10
    for i, st in enumerate(["placed", "picked_up", "delivered"]):
        events.append({"order_id": oid, "status": st, "lsn": lsn + i})
arrival = sorted(events, key=lambda e: e["lsn"] + (rnd.random() < 0.03) * rnd.randint(1, 8))   # 3% reordered


def upsert(evts, by_lsn):
    table = {}
    for e in evts:
        cur = table.get(e["order_id"])
        if by_lsn and cur and cur["lsn"] >= e["lsn"]:
            continue                                     # stale event: ignore
        table[e["order_id"]] = e
    return table


for name, by_lsn in [("arrival order (last write wins)", False), ("by LSN (newer wins)", True)]:
    t = upsert(arrival, by_lsn)
    wrong = sum(1 for r in t.values() if r["status"] != "delivered")
    print(f"{name:32s}: orders not showing 'delivered': {wrong}")
print("\nSQL version: MERGE ... WHEN MATCHED AND s.lsn > t.lsn THEN UPDATE; keep lsn (or updated_at + tie-breaker) "
      "on every row. Kafka: key by order_id so one order's events stay in one partition, in order.")
