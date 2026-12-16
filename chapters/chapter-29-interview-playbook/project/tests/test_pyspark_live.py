"""Hand-checked answers for the 12 live-coding prompts."""
from datetime import date, datetime

import pytest

import live_coding as lc


@pytest.fixture(scope="module")
def spark():
    s = lc.spark_session()
    yield s
    s.stop()


def ts(s):
    return datetime.fromisoformat(s)


def test_latest_per_key(spark):
    df = spark.createDataFrame([(1, ts("2026-01-01 10:00"), 1, "a"), (1, ts("2026-01-01 11:00"), 2, "b"),
                                (1, ts("2026-01-01 11:00"), 3, "c"), (2, ts("2026-01-01 09:00"), 4, "z")],
                               "k int, t timestamp, ingest_id int, v string")
    got = {r.k: r.v for r in lc.latest_per_key(df, "k", "t", "ingest_id").collect()}
    assert got == {1: "c", 2: "z"}


def test_second_highest(spark):
    df = spark.createDataFrame([("Pune", 500.0), ("Pune", 500.0), ("Pune", 300.0), ("Pune", 100.0),
                                ("Goa", 50.0)], "city string, amount double")
    assert [(r.city, r.amount) for r in lc.second_highest(df).collect()] == [("Pune", 300.0)]


def test_running_total(spark):
    df = spark.createDataFrame([(1, ts("2026-01-01 10:00"), 10.0), (1, ts("2026-01-02 10:00"), 5.0),
                                (2, ts("2026-01-01 10:00"), 7.0)], "customer_id int, order_time timestamp, amount double")
    got = sorted((r.customer_id, r.running_revenue) for r in lc.running_total(df).collect())
    assert got == [(1, 10.0), (1, 15.0), (2, 7.0)]


def test_sessionize(spark):
    rows = [(1, ts("2026-01-01 10:00")), (1, ts("2026-01-01 10:20")), (1, ts("2026-01-01 11:00")),
            (2, ts("2026-01-01 10:00"))]
    df = spark.createDataFrame(rows, "user_id int, ts timestamp")
    got = sorted((r.user_id, str(r.ts), r.session_id) for r in lc.sessionize(df).collect())
    assert [g[2] for g in got] == ["1-1", "1-1", "1-2", "2-1"]


def test_status_pivot(spark):
    df = spark.createDataFrame([("Pune", "delivered"), ("Pune", "cancelled"), ("Goa", "delivered")],
                               "city string, status string")
    got = {r.city: (r.delivered, r.cancelled, r.refunded) for r in lc.status_pivot(df).collect()}
    assert got == {"Pune": (1, 1, 0), "Goa": (1, 0, 0)}


def test_ordered_every_month(spark):
    df = spark.createDataFrame([(1, ts("2026-01-05 00:00")), (1, ts("2026-02-05 00:00")),
                                (2, ts("2026-01-09 00:00"))], "customer_id int, order_time timestamp")
    assert [r.customer_id for r in lc.ordered_every_month(df).collect()] == [1]


def test_item_totals(spark):
    df = spark.createDataFrame([([("A", 2), ("B", 1)],), ([("A", 3)],)],
                               "items array<struct<sku:string,qty:int>>")
    assert {r.sku: r.qty for r in lc.item_totals(df).collect()} == {"A": 5, "B": 1}


def test_enrich(spark):
    o = spark.createDataFrame([(1, 10), (2, 99)], "order_id int, restaurant_id int")
    r = spark.createDataFrame([(10, "Dosa Hut")], "restaurant_id int, restaurant_name string")
    assert {x.order_id: x.restaurant_name for x in lc.enrich(o, r).collect()} == {1: "Dosa Hut", 2: "UNKNOWN"}


def test_reconcile(spark):
    s = spark.createDataFrame([(1, "a"), (2, "b"), (3, "c")], "id int, v string")
    t = spark.createDataFrame([(1, "a"), (2, "X"), (4, "d")], "id int, v string")
    out = {k: sorted(r.id for r in v.collect()) for k, v in lc.reconcile(s, t, "id").items()}
    assert out == {"missing": [3], "extra": [4], "changed": [2]}


def test_rolling_7d_avg(spark):
    d = spark.createDataFrame([(date(2026, 1, 1), 7), (date(2026, 1, 2), 14), (date(2026, 1, 9), 21)],
                              "day date, orders int")
    got = {r.day.day: r.avg_7d for r in lc.rolling_7d_avg(d).collect()}
    assert got == {1: 7.0, 2: 10.5, 9: 21.0}   # Jan 9's window (3-9) has no Jan 1 or 2


def test_scd2(spark):
    cur = spark.createDataFrame([(1, "Pune", date(2026, 1, 1), None, True),
                                 (2, "Goa", date(2026, 1, 1), None, True)],
                                "id int, city string, valid_from date, valid_to date, is_current boolean")
    ch = spark.createDataFrame([(1, "Mumbai"), (2, "Goa"), (3, "Delhi")], "id int, city string")
    rows = sorted((r.id, r.city, r.is_current) for r in lc.scd2(cur, ch, "2026-02-01").collect())
    assert rows == [(1, "Mumbai", True), (1, "Pune", False), (2, "Goa", True), (3, "Delhi", True)]


def test_top_words(spark):
    df = spark.createDataFrame([("Error: disk full",), ("error, retry",), ("Disk OK",)], "msg string")
    assert [(r.w, r["count"]) for r in lc.top_words(df, 2).collect()] == [("disk", 2), ("error", 2)]
