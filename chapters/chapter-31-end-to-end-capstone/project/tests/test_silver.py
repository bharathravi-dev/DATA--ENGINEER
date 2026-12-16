"""Unit tests for the silver transforms and merges, on tiny hand-made Debezium messages."""
import json

from pipeline import silver


def cdc(op, before, after, lsn, ts=0):
    return json.dumps({"before": before, "after": after, "op": op, "ts_ms": ts, "source": {"lsn": lsn}})


def order(oid, status, amount="100.00", placed="2026-12-01T15:00:00Z"):
    return {"order_id": oid, "customer_id": 1, "restaurant_id": 1, "amount": amount, "status": status,
            "placed_at": placed, "updated_at": placed}


def batch(spark, values):
    return spark.createDataFrame([(v,) for v in values], "value string")


def orders_changes(spark, msgs):
    return silver.typed_orders(silver.parse_cdc(batch(spark, msgs), silver.ORDER_COLS, "order_id"))


def test_parse_cdc_uses_before_image_for_deletes(spark):
    df = silver.parse_cdc(batch(spark, [cdc("d", order(5, "placed"), None, 10)]), silver.ORDER_COLS, "order_id")
    r = df.collect()[0]
    assert (r.order_id, r._op, r._lsn) == (5, "d", 10)


def test_latest_change_wins_by_lsn_not_arrival_order(spark):
    msgs = [cdc("u", None, order(1, "delivered"), 30), cdc("c", None, order(1, "placed"), 10)]
    r = silver.latest_per_key(orders_changes(spark, msgs), "order_id").collect()
    assert len(r) == 1 and r[0].status == "delivered"


def test_order_date_is_the_india_business_day(spark):
    # 20:00 UTC on Dec 1 is 01:30 IST on Dec 2
    r = orders_changes(spark, [cdc("c", None, order(1, "placed", placed="2026-12-01T20:00:00Z"), 1)]).collect()[0]
    assert str(r.order_date) == "2026-12-02"


def test_merge_is_idempotent_and_ignores_stale_changes(spark, tmp_path):
    path = tmp_path / "orders"
    first = [cdc("c", None, order(1, "placed"), 10), cdc("u", None, order(1, "delivered"), 20),
             cdc("c", None, order(2, "placed"), 11), cdc("d", order(2, "placed"), None, 21)]
    silver.merge_type1(spark, orders_changes(spark, first), path, "order_id")
    silver.merge_type1(spark, orders_changes(spark, first), path, "order_id")          # replay
    silver.merge_type1(spark, orders_changes(spark, [cdc("u", None, order(1, "placed"), 5)]), path, "order_id")  # stale
    rows = spark.read.format("delta").load(str(path)).collect()
    assert [(r.order_id, r.status) for r in rows] == [(1, "delivered")]


def cust(cid, city, updated):
    return {"customer_id": cid, "name": f"C{cid}", "email": f"c{cid}@x", "city": city,
            "created_at": "2026-06-01T00:00:00Z", "updated_at": updated}


def test_scd2_keeps_history_and_one_current_row(spark, tmp_path):
    path = tmp_path / "customers"
    ch = lambda msgs: silver.parse_cdc(batch(spark, msgs), silver.CUSTOMER_COLS, "customer_id")  # noqa: E731
    silver.merge_scd2(spark, ch([cdc("c", None, cust(1, "Pune", "2026-06-01T00:00:00Z"), 1)]), path)
    silver.merge_scd2(spark, ch([cdc("u", None, cust(1, "Chennai", "2026-12-02T04:30:00Z"), 5)]), path)
    silver.merge_scd2(spark, ch([cdc("u", None, cust(1, "Chennai", "2026-12-02T04:30:00Z"), 5)]), path)  # replay
    rows = spark.read.format("delta").load(str(path)).orderBy("valid_from").collect()
    assert [(r.city, r.is_current) for r in rows] == [("Pune", False), ("Chennai", True)]
    assert rows[0].valid_to == rows[1].valid_from


def test_events_quarantine_and_dedupe(spark):
    good_ev = {"event_id": "e1", "user_id": 7, "session_id": "s", "event_name": "app_open",
               "event_ts": "2026-12-01T10:00:00+05:30", "platform": "ios"}
    vals = [json.dumps(good_ev), json.dumps(good_ev), json.dumps(dict(good_ev, event_id="e2", user_id=None)),
            "{not json", ""]
    b = spark.createDataFrame([(v, i, 0) for i, v in enumerate(vals)], "value string, offset long, partition int")
    good, bad = silver.split_events(b)
    assert good.count() == 1
    assert sorted(r.reason for r in bad.collect()) == ["missing_user_id", "unparseable_json", "unparseable_json"]


def test_ratings_out_of_range_are_quarantined(spark):
    df = spark.createDataFrame(
        [("r1", 1, 1, 5, "", "2026-12-01T10:00:00+00:00", "t1", "b"),
         ("r1", 1, 1, 4, "", "2026-12-01T10:00:00+00:00", "t2", "b"),
         ("r2", 2, 1, 0, "", "2026-12-01T10:00:00+00:00", "t1", "b")],
        "rating_id string, order_id long, restaurant_id int, stars int, comment string, rated_at string, "
        "ingested_at string, batch_id string")
    good, bad = silver.split_ratings(df)
    assert [(r.rating_id, r.stars) for r in good.collect()] == [("r1", 4)]      # newest ingest wins
    assert bad.count() == 1
