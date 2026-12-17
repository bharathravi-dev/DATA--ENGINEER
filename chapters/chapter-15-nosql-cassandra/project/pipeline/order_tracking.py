"""Chapter 15 mini project: FoodRun order tracking on Cassandra.

The mobile app and kitchen screens need four queries at low latency, at any scale, even with a node down:
  Q1 my orders (customer), newest first                -> orders_by_customer        PK ((customer_id), order_time DESC, order_id)
  Q2 a restaurant's orders today, by time               -> orders_by_restaurant_day  PK ((restaurant_id, day), order_time, order_id)
  Q3 the latest status of an order + its timeline       -> status_by_order           PK ((order_id), status_time DESC)
  Q4 where is my rider (last position, expires)         -> rider_location            PK ((rider_id), ts DESC), TTL 1 h
plus a daily counter per restaurant                   -> restaurant_daily_counts   (counter table)

Loads 20,000 orders and 60,000 status events with prepared statements + execute_concurrent at LOCAL_QUORUM,
answers the queries, repeats them with a node down, and checks every answer against a ground truth kept in Python.
"""
import random
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cassandra import ConsistencyLevel as CL  # noqa: E402
from cassandra.concurrent import execute_concurrent_with_args  # noqa: E402
from common import recreate_keyspace, session, start_nodes, stop_node, up_nodes, wait_all_up  # noqa: E402

KS = "foodrun_tracking"
STATUSES = ["PLACED", "ACCEPTED", "PICKED_UP", "DELIVERED"]
SCHEMA = [
    """CREATE TABLE orders_by_customer (customer_id int, order_time timestamp, order_id int, restaurant_id int, amount decimal,
       PRIMARY KEY ((customer_id), order_time, order_id)) WITH CLUSTERING ORDER BY (order_time DESC, order_id ASC)""",
    """CREATE TABLE orders_by_restaurant_day (restaurant_id int, day date, order_time timestamp, order_id int, customer_id int,
       amount decimal, PRIMARY KEY ((restaurant_id, day), order_time, order_id))""",
    """CREATE TABLE status_by_order (order_id int, status_time timestamp, status text, rider_id int,
       PRIMARY KEY ((order_id), status_time)) WITH CLUSTERING ORDER BY (status_time DESC)""",
    """CREATE TABLE rider_location (rider_id int, ts timestamp, lat double, lon double,
       PRIMARY KEY ((rider_id), ts)) WITH CLUSTERING ORDER BY (ts DESC) AND default_time_to_live = 3600""",
    """CREATE TABLE restaurant_daily_counts (restaurant_id int, day date, orders counter, PRIMARY KEY ((restaurant_id), day))""",
]


def day_of(t):
    return t.date()


def generate(n_orders=20000, seed=15):
    """Orders over 7 days, 5,000 customers, 50 restaurants (a few popular), 3 status events after PLACED for most."""
    rng = random.Random(seed)
    t0 = datetime(2026, 3, 1)
    orders, statuses, truth_latest = [], [], {}
    for oid in range(1, n_orders + 1):
        cust = rng.randint(1, 5000)
        rest = rng.choice(list(range(1, 51)) + [1, 2, 3] * 10)
        t = t0 + timedelta(seconds=rng.randrange(7 * 86400))
        amt = Decimal(str(round(rng.uniform(100, 1200), 2)))
        orders.append((oid, cust, rest, t, amt))
        steps = rng.choice([1, 2, 3, 4, 4, 4, 4, 4])                   # some orders still in progress
        rider = rng.randint(1, 400)
        for k in range(steps):
            statuses.append((oid, t + timedelta(minutes=[0, 3, 15, 34][k]), STATUSES[k], rider if k >= 2 else None))
        truth_latest[oid] = STATUSES[steps - 1]
    return orders, statuses, truth_latest


def create_schema(s, rf):
    recreate_keyspace(s, KS, rf=rf)
    for ddl in SCHEMA:
        s.execute(ddl)


def load(s, orders, statuses, cl=CL.LOCAL_QUORUM, concurrency=100):
    ps = {
        "c": s.prepare("INSERT INTO orders_by_customer (customer_id, order_time, order_id, restaurant_id, amount) VALUES (?,?,?,?,?)"),
        "r": s.prepare("INSERT INTO orders_by_restaurant_day (restaurant_id, day, order_time, order_id, customer_id, amount) VALUES (?,?,?,?,?,?)"),
        "s": s.prepare("INSERT INTO status_by_order (order_id, status_time, status, rider_id) VALUES (?,?,?,?)"),
        "n": s.prepare("UPDATE restaurant_daily_counts SET orders = orders + 1 WHERE restaurant_id = ? AND day = ?"),
    }
    for p in ps.values():
        p.consistency_level = cl
    t = time.time()
    writes = 0
    for key, args in [("c", [(c, ts, o, r, a) for o, c, r, ts, a in orders]),
                      ("r", [(r, day_of(ts), ts, o, c, a) for o, c, r, ts, a in orders]),
                      ("s", statuses),
                      ("n", [(r, day_of(ts)) for o, c, r, ts, a in orders])]:
        res = execute_concurrent_with_args(s, ps[key], args, concurrency=concurrency, raise_on_first_error=True)
        writes += len(res)
    return writes, time.time() - t


def timed(fn, n=200):
    lat = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        lat.append((time.perf_counter() - t) * 1000)
    lat.sort()
    return statistics.median(lat), lat[int(len(lat) * 0.99) - 1]


def queries(s, cl=CL.LOCAL_QUORUM):
    q = {
        "Q1": s.prepare("SELECT order_id, order_time, amount FROM orders_by_customer WHERE customer_id = ? LIMIT 10"),
        "Q2": s.prepare("SELECT order_id, order_time FROM orders_by_restaurant_day WHERE restaurant_id = ? AND day = ?"),
        "Q3": s.prepare("SELECT status, status_time FROM status_by_order WHERE order_id = ? LIMIT 1"),
        "Q3t": s.prepare("SELECT status, status_time FROM status_by_order WHERE order_id = ?"),
        "Q4": s.prepare("SELECT lat, lon, ts FROM rider_location WHERE rider_id = ? LIMIT 1"),
        "CNT": s.prepare("SELECT orders FROM restaurant_daily_counts WHERE restaurant_id = ? AND day = ?"),
    }
    for p in q.values():
        p.consistency_level = cl
    return q


def check(s, q, orders, truth_latest, rng):
    by_cust, by_rest_day = defaultdict(list), defaultdict(list)
    for o, c, r, ts, a in orders:
        by_cust[c].append((ts, o))
        by_rest_day[(r, day_of(ts))].append(o)
    ok = {"Q1": 0, "Q2": 0, "Q3": 0, "CNT": 0}
    sample = rng.sample(orders, 300)
    for o, c, r, ts, a in sample:
        want = [x[1] for x in sorted(by_cust[c], key=lambda x: (-x[0].timestamp(), x[1]))[:10]]
        ok["Q1"] += [row.order_id for row in s.execute(q["Q1"], (c,))] == want
        ok["Q2"] += sorted(row.order_id for row in s.execute(q["Q2"], (r, day_of(ts)))) == sorted(by_rest_day[(r, day_of(ts))])
        ok["Q3"] += s.execute(q["Q3"], (o,)).one().status == truth_latest[o]
        ok["CNT"] += s.execute(q["CNT"], (r, day_of(ts))).one().orders == len(by_rest_day[(r, day_of(ts))])
    return {k: f"{v}/300" for k, v in ok.items()}


def main():
    nodes = len(up_nodes())
    rf = 3 if nodes >= 3 else 1
    rng = random.Random(7)
    s = session()
    create_schema(s, rf)
    print(f"== cluster: {nodes} node(s); keyspace {KS} with replication_factor {rf}; writes and reads at LOCAL_QUORUM ==")
    orders, statuses, truth_latest = generate()
    writes, secs = load(s, orders, statuses)
    print(f"    loaded {len(orders):,} orders and {len(statuses):,} status events = {writes:,} writes in {secs:.1f}s "
          f"({writes / secs:,.0f} writes/s from one Python process, concurrency 100)")

    loc = s.prepare("INSERT INTO rider_location (rider_id, ts, lat, lon) VALUES (?, ?, ?, ?)")
    now = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    execute_concurrent_with_args(s, loc, [(42, now - timedelta(seconds=30 - k), 18.52 + k / 1000, 73.85) for k in range(30)])

    q = queries(s)
    o = orders[123]
    print("\n== the app's queries (each reads one partition) ==")
    r1 = list(s.execute(q["Q1"], (o[1],)))
    print(f"    Q1 customer {o[1]}: {len(r1)} orders, newest {r1[0].order_time:%Y-%m-%d %H:%M} (order {r1[0].order_id})")
    r2 = list(s.execute(q["Q2"], (1, datetime(2026, 3, 4).date())))
    print(f"    Q2 restaurant 1 on 2026-03-04: {len(r2)} orders, first {r2[0].order_time:%H:%M}, last {r2[-1].order_time:%H:%M}")
    r3 = list(s.execute(q["Q3t"], (o[0],)))
    print(f"    Q3 order {o[0]} latest: {r3[0].status}; timeline (newest first): {[x.status for x in r3]}")
    r4 = s.execute(q["Q4"], (42,)).one()
    print(f"    Q4 rider 42 last position: ({r4.lat:.3f}, {r4.lon:.3f}) at {r4.ts:%H:%M:%S} (TTL 1 h, old points expire)")
    print(f"    daily counter restaurant 1 on 2026-03-04: {s.execute(q['CNT'], (1, datetime(2026, 3, 4).date())).one().orders}")

    print("\n== latency over 200 random calls each (median / p99 ms) ==")
    for name, fn in [("Q1", lambda: s.execute(q["Q1"], (rng.randint(1, 5000),))),
                     ("Q2", lambda: s.execute(q["Q2"], (rng.randint(1, 50), datetime(2026, 3, rng.randint(1, 7)).date()))),
                     ("Q3", lambda: s.execute(q["Q3"], (rng.randint(1, 20000),)))]:
        med, p99 = timed(fn)
        print(f"    {name}: {med:.2f} / {p99:.2f}")

    print("\n== correctness vs ground truth (300 random orders) ==")
    print("   ", check(s, q, orders, truth_latest, rng))

    if rf == 3:
        print("\n== node 3 down: the app keeps working at LOCAL_QUORUM (2 of 3 replicas) ==")
        s.cluster.shutdown()
        stop_node(3)
        s = session(keyspace=KS)
        q = queries(s)
        extra = [(20001 + i, 1, 1, datetime(2026, 3, 7, 23, 0) + timedelta(seconds=i), Decimal("100.00")) for i in range(100)]
        extra_status = [(x[0], x[3], "PLACED", None) for x in extra]
        w, secs = load(s, extra, extra_status)
        orders += extra
        truth_latest.update({x[0]: "PLACED" for x in extra})
        print(f"    wrote {len(extra)} new orders ({w} writes) with a node down; reads:", check(s, q, orders, truth_latest, rng))
        s.cluster.shutdown()
        start_nodes(3)
        s = session(keyspace=KS)
        wait_all_up(s, 3)
        print("    node 3 restarted; nodes 1 and 2 replay the hints they stored for it (missed writes)")
        q = queries(s, cl=CL.ALL)
        time.sleep(10)
        print("    reads at ALL (every replica must answer) after restart:", check(s, q, orders, truth_latest, rng))
        new_ok = sum(s.execute(q["Q3"], (x[0],)).one().status == "PLACED" for x in extra)
        print(f"    the 100 orders written while node 3 was down, read at ALL: {new_ok}/100")

    print("\n== what NOT to do ==")
    t = time.perf_counter()
    n = len(list(s.execute("SELECT order_id FROM orders_by_customer WHERE restaurant_id = 1 ALLOW FILTERING", timeout=120)))
    print(f"    'all orders of restaurant 1' from orders_by_customer with ALLOW FILTERING: {n} rows in "
          f"{(time.perf_counter() - t) * 1000:.0f} ms (full scan of every partition)")
    print("    vs Q2, one partition per restaurant-day: the median above. The gap grows with table size; the scan doesn't scale.")
    s.cluster.shutdown()


if __name__ == "__main__":
    main()
