"""Chapter 15 tests. The first three need no database; the last two run only if Cassandra is up on 127.0.0.1."""
import re
from decimal import Decimal

import pytest

from common import up_nodes
from pipeline.order_tracking import SCHEMA, STATUSES, generate

needs_cassandra = pytest.mark.skipif("127.0.0.1" not in up_nodes(), reason="Cassandra not running (./cassandra/start_cluster.sh)")


def test_generate_is_deterministic_and_consistent():
    o1, s1, t1 = generate(500)
    o2, s2, t2 = generate(500)
    assert o1 == o2 and s1 == s2
    assert len(o1) == 500 and all(isinstance(a, Decimal) for *_, a in o1)
    last = {}
    for oid, ts, status, rider in sorted(s1, key=lambda x: (x[0], x[1])):
        last[oid] = status
    assert last == t1                                     # truth = last status in time order


def test_status_events_follow_lifecycle_order():
    _, statuses, _ = generate(300)
    by_order = {}
    for oid, ts, st, _ in sorted(statuses, key=lambda x: (x[0], x[1])):
        by_order.setdefault(oid, []).append(st)
    assert all(v == STATUSES[:len(v)] for v in by_order.values())


def test_every_table_has_a_partition_key_matching_its_query():
    keys = {re.search(r"CREATE TABLE (\w+)", d).group(1): re.search(r"PRIMARY KEY \(\(([^)]*)\)", d).group(1) for d in SCHEMA}
    assert keys == {"orders_by_customer": "customer_id", "orders_by_restaurant_day": "restaurant_id, day",
                    "status_by_order": "order_id", "rider_location": "rider_id", "restaurant_daily_counts": "restaurant_id"}


@pytest.fixture(scope="module")
def loaded():
    from cassandra.cluster import Cluster
    from pipeline import order_tracking as ot
    cluster = Cluster(["127.0.0.1"], protocol_version=5)
    s = cluster.connect()
    ot.KS = "foodrun_tracking_test"
    ot.create_schema(s, rf=1)
    orders, statuses, truth = generate(400, seed=3)
    from cassandra import ConsistencyLevel as CL
    ot.load(s, orders, statuses, cl=CL.ONE)
    yield s, ot, orders, truth
    s.execute("DROP KEYSPACE IF EXISTS foodrun_tracking_test")
    cluster.shutdown()


@needs_cassandra
def test_latest_status_matches_truth(loaded):
    s, ot, orders, truth = loaded
    q = ot.queries(s, cl=1)
    assert all(s.execute(q["Q3"], (oid,)).one().status == truth[oid] for oid in list(truth)[:100])


@needs_cassandra
def test_customer_orders_newest_first(loaded):
    s, ot, orders, truth = loaded
    q = ot.queries(s, cl=1)
    cust = orders[0][1]
    got = [r.order_time for r in s.execute(q["Q1"], (cust,))]
    assert got == sorted(got, reverse=True) and len(got) == sum(1 for o in orders if o[1] == cust)
