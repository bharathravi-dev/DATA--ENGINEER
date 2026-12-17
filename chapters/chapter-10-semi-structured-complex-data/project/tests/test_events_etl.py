"""Unit tests for the Chapter 10 events ETL. Run: python -m pytest -q tests"""
import json

from pyspark.testing import assertDataFrameEqual

import foodrun_events_etl as etl


def event(order_id, items, coupon=None, tags=None, method="UPI"):
    return {"event_id": "e-%d" % order_id, "event_type": "order_placed", "event_ts": "2026-03-05T12:00:00Z",
            "order": {"order_id": order_id,
                      "customer": {"id": 7, "city": "Mumbai", "address": {"pin": "400001", "geo": {"lat": 19.0, "lon": 72.8}}},
                      "restaurant": {"id": 4, "name": "Slice Street"}, "items": items,
                      "payment": {"method": method, "coupon": coupon}},
            "tags": tags or {"platform": "ios"}}


def item(sku, qty, price, addons=None):
    return {"sku": sku, "name": sku, "qty": qty, "price": price, "addons": addons or []}


def load(spark, tmp_path, lines):
    p = tmp_path / "events.jsonl"
    p.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n")
    return etl.read_events(spark, str(p)).cache()


def test_basket_total_uses_qty_times_price(spark, tmp_path):
    raw = load(spark, tmp_path, [event(1, [item("A", 2, 100.0), item("B", 1, 50.0)])])
    ev, _ = etl.split_bad(raw)
    r = etl.silver_orders(ev).first()
    assert (r.n_items, r.basket_total) == (2, 250.0)


def test_items_keep_line_numbers_and_empty_baskets_disappear(spark, tmp_path):
    raw = load(spark, tmp_path, [event(1, [item("A", 2, 100.0), item("B", 1, 50.0)]), event(2, [])])
    ev, _ = etl.split_bad(raw)
    out = etl.silver_order_items(ev).select("order_id", "line_no", "sku", "line_total")
    assertDataFrameEqual(out, spark.createDataFrame([(1, 1, "A", 200.0), (1, 2, "B", 50.0)],
                                                    "order_id BIGINT, line_no INT, sku STRING, line_total DOUBLE"))
    assert etl.silver_orders(ev).filter("order_id = 2").first().n_items == 0


def test_bad_json_and_missing_order_id_are_quarantined(spark, tmp_path):
    no_id = event(3, [item("A", 1, 1.0)])
    no_id["order"].pop("order_id")
    raw = load(spark, tmp_path, [event(1, [item("A", 1, 1.0)]), '{"broken": ', no_id])
    ev, bad = etl.split_bad(raw)
    assert ev.count() == 1 and bad.count() == 2


def test_tags_stay_a_map_with_any_keys(spark, tmp_path):
    raw = load(spark, tmp_path, [event(1, [], tags={"platform": "web", "experiment": "new_checkout"})])
    ev, _ = etl.split_bad(raw)
    r = etl.silver_orders(ev).first()
    assert r.tags == {"platform": "web", "experiment": "new_checkout"}


def test_missing_payment_method_becomes_unknown(spark, tmp_path):
    raw = load(spark, tmp_path, [event(1, [], method=None)])
    ev, _ = etl.split_bad(raw)
    assert etl.silver_orders(ev).first().payment_method == "UNKNOWN"


def test_drift_report_finds_new_fields(spark, tmp_path):
    e = event(1, [dict(item("A", 1, 1.0), spice_level="hot")])
    e["order"]["delivery_fee"] = 25.0
    p = tmp_path / "d.jsonl"
    p.write_text(json.dumps(e) + "\n")
    rep = etl.drift_report(spark, str(p), sampling_ratio=1.0)   # 1 row: sample everything
    assert rep["new_fields"] == ["order.delivery_fee", "order.items[].spice_level"]


def test_gold_sku_daily(spark):
    items = spark.createDataFrame([("2026-03-05", 1, "A", "A", 2, 200.0), ("2026-03-05", 2, "A", "A", 1, 100.0)],
                                  "order_date STRING, order_id INT, sku STRING, name STRING, qty INT, line_total DOUBLE")
    r = etl.gold_sku_daily(items).first()
    assert (r.qty, r.revenue, r.orders) == (3, 300.0, 2)
