"""Lab 03: query-first data modeling for FoodRun on Cassandra.

App queries (decided BEFORE designing tables):
  Q1  a customer's orders, newest first                      -> orders_by_customer
  Q2  a restaurant's orders for one day (kitchen screen)      -> orders_by_restaurant_day   (bucketed by day)
  Q3  the status timeline of one order                        -> order_status_by_order
Each query reads ONE partition. The same order is written to several tables (denormalization).
"""
import random
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cassandra import InvalidRequest  # noqa: E402
from cassandra.query import BatchStatement, BatchType  # noqa: E402
from common import nodetool, recreate_keyspace, rows, session  # noqa: E402

s = session()
recreate_keyspace(s, "foodrun_lab03", rf=1)
s.execute("""CREATE TABLE orders_by_customer (customer_id int, order_time timestamp, order_id int, restaurant_id int, amount decimal,
             PRIMARY KEY ((customer_id), order_time, order_id)) WITH CLUSTERING ORDER BY (order_time DESC, order_id ASC)""")
s.execute("""CREATE TABLE orders_by_restaurant_day (restaurant_id int, day date, order_time timestamp, order_id int, customer_id int, amount decimal,
             PRIMARY KEY ((restaurant_id, day), order_time, order_id))""")
s.execute("""CREATE TABLE order_status_by_order (order_id int, status_time timestamp, status text,
             PRIMARY KEY ((order_id), status_time))""")
s.execute("""CREATE TABLE restaurant_unbucketed (restaurant_id int, order_time timestamp, order_id int,
             PRIMARY KEY ((restaurant_id), order_time, order_id))""")

ins_c = s.prepare("INSERT INTO orders_by_customer (customer_id, order_time, order_id, restaurant_id, amount) VALUES (?,?,?,?,?)")
ins_r = s.prepare("INSERT INTO orders_by_restaurant_day (restaurant_id, day, order_time, order_id, customer_id, amount) VALUES (?,?,?,?,?,?)")
ins_s = s.prepare("INSERT INTO order_status_by_order (order_id, status_time, status) VALUES (?,?,?)")
ins_u = s.prepare("INSERT INTO restaurant_unbucketed (restaurant_id, order_time, order_id) VALUES (?,?,?)")

rng = random.Random(15)
t0 = datetime(2026, 3, 1)
N = 3000
start = time.time()
for oid in range(1, N + 1):
    cust, rest = rng.randint(1, 300), rng.choice([1] * 8 + list(range(2, 21)))   # restaurant 1 is very popular
    t = t0 + timedelta(minutes=rng.randrange(14 * 24 * 60))
    amt = Decimal(str(round(rng.uniform(100, 900), 2)))
    b = BatchStatement(batch_type=BatchType.LOGGED)          # all-or-nothing across the denormalized tables
    b.add(ins_c, (cust, t, oid, rest, amt))
    b.add(ins_r, (rest, t.date(), t, oid, cust, amt))
    b.add(ins_s, (oid, t, "PLACED"))
    b.add(ins_s, (oid, t + timedelta(minutes=12), "PICKED_UP"))
    b.add(ins_s, (oid, t + timedelta(minutes=31), "DELIVERED"))
    s.execute(b)
    s.execute(ins_u, (rest, t, oid))
print(f"== loaded {N} orders into 3 query tables with logged batches in {time.time() - start:.1f}s ==")

print("\n== Q1: customer 42's orders, newest first (one partition) ==")
for r in rows(s.execute("SELECT order_time, order_id, restaurant_id, amount FROM orders_by_customer WHERE customer_id = 42 LIMIT 3")):
    print(f"    {r[0]:%Y-%m-%d %H:%M} order {r[1]} restaurant {r[2]} amount {r[3]}")

print("\n== Q2: restaurant 1, 2026-03-05, between 12:00 and 14:00 (one partition, clustering range) ==")
q2 = rows(s.execute("SELECT order_time, order_id FROM orders_by_restaurant_day WHERE restaurant_id = 1 AND day = %s "
                    "AND order_time >= %s AND order_time < %s", (date(2026, 3, 5), datetime(2026, 3, 5, 12), datetime(2026, 3, 5, 14))))
print(f"    {len(q2)} orders, first: {q2[0][0]:%H:%M} order {q2[0][1]}" if q2 else "    none")

print("\n== Q3: order 7's status timeline ==")
for r in rows(s.execute("SELECT status_time, status FROM order_status_by_order WHERE order_id = 7")):
    print(f"    {r[0]:%Y-%m-%d %H:%M} {r[1]}")

print("\n== What you CAN'T do: query by a non-key column ==")
try:
    s.execute("SELECT * FROM orders_by_customer WHERE restaurant_id = 3")
except InvalidRequest as e:
    print("    WHERE restaurant_id = 3 ->", str(e).split("message=")[-1][:150].strip('"'))
t = time.time()
n = len(rows(s.execute("SELECT order_id FROM orders_by_customer WHERE restaurant_id = 3 ALLOW FILTERING")))
print(f"    with ALLOW FILTERING: {n} rows, but it scanned all {N} rows on every node ({(time.time() - t) * 1000:.0f} ms here;"
      " on a billion-row table it times out)")
try:
    s.execute("SELECT * FROM orders_by_restaurant_day WHERE restaurant_id = 1")
except InvalidRequest as e:
    print("    partition key half missing (no day) ->", str(e).split("message=")[-1][:110].strip('"'))

print("\n== Storage-attached index (SAI, new in Cassandra 5.0) for an occasional secondary lookup ==")
s.execute("CREATE INDEX IF NOT EXISTS ON orders_by_customer (restaurant_id) USING 'sai'")
time.sleep(3)
n2 = len(rows(s.execute("SELECT order_id FROM orders_by_customer WHERE restaurant_id = 3")))
print(f"    WHERE restaurant_id = 3 now works without ALLOW FILTERING: {n2} rows")
print("    Still fans out to every node; best combined with the partition key, e.g. WHERE customer_id=? AND restaurant_id=?")

print("\n== Partition size: why Q2's table is bucketed by day ==")
for n in (1,):
    nodetool("flush", "foodrun_lab03", node=n)
sizes = Counter(r[0] for r in rows(s.execute("SELECT restaurant_id FROM restaurant_unbucketed")))
sizes_day = Counter((r[0], r[1]) for r in rows(s.execute("SELECT restaurant_id, day FROM orders_by_restaurant_day")))
print(f"    unbucketed (restaurant_id): biggest partition = restaurant {sizes.most_common(1)[0][0]} with {sizes.most_common(1)[0][1]} rows,"
      f" grows forever")
(big, big_day), cnt = sizes_day.most_common(1)[0]
print(f"    bucketed (restaurant_id, day): biggest partition = {cnt} rows (restaurant {big}, {big_day}); bounded by one day")
st = [l.strip() for l in nodetool("tablestats", "foodrun_lab03.restaurant_unbucketed").splitlines() if "Compacted partition maximum bytes" in l]
print(f"    tablestats restaurant_unbucketed: {st[0] if st else 'n/a'}")
print("    Rule of thumb: keep partitions under ~100 MB and ~100k rows; pick a bucket (day, hour, month) that keeps them there.")

print("\n== TTL: rider locations that expire by themselves ==")
s.execute("CREATE TABLE rider_location (rider_id int, ts timestamp, lat double, lon double, PRIMARY KEY ((rider_id), ts)) "
          "WITH CLUSTERING ORDER BY (ts DESC) AND default_time_to_live = 3600")
s.execute("INSERT INTO rider_location (rider_id, ts, lat, lon) VALUES (42, toTimestamp(now()), 18.52, 73.85) USING TTL 2")
print("    inserted with TTL 2s; ttl(lat) =", s.execute("SELECT ttl(lat) FROM rider_location WHERE rider_id = 42").one()[0])
time.sleep(3)
print("    after 3 s:", rows(s.execute("SELECT * FROM rider_location WHERE rider_id = 42")), "(expired: becomes a tombstone, removed at compaction)")
s.cluster.shutdown()
