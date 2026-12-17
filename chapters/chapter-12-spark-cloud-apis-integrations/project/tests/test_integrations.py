import sqlite3
import time

import pytest
from pyspark.sql import functions as F

from api.client import Client, APIError
from api.mock_partner_api import PartnerAPI, PartnerData, TOKEN
from common import make_orders_db
from pipeline.foodrun_integrations import (build_gold, ingest_orders, ingest_ratings, load_state, merge_latest,
                                           minus_seconds, save_state, simulate_orders_next_day)


def test_client_follows_every_cursor_page(api):
    c = Client(api.base_url, TOKEN)
    pages = list(c.iter_ratings(limit=70))
    ids = [r["restaurant_id"] for p in pages for r in p]
    assert len(pages) == 5 and len(ids) == 300 and len(set(ids)) == 300


def test_client_retries_429_and_503_but_not_401():
    a = PartnerAPI(data=PartnerData(n_restaurants=300, seed=3), rate=3, fail_every=4).start()
    try:
        c = Client(a.base_url, TOKEN, max_retries=8, backoff=0.05, sleep=lambda s: time.sleep(min(s, 0.4)))
        rows = [r for p in c.iter_ratings(limit=50) for r in p]
        assert len(rows) == 300 and c.stats["retries"] > 0
        with pytest.raises(APIError, match="401"):
            Client(a.base_url, "bad", max_retries=3).get("/v1/ratings")
    finally:
        a.stop()


def test_state_file_round_trip_and_overlap_math(tmp_path):
    p = tmp_path / "state.json"
    assert load_state(p) == {}
    save_state(p, {"ratings_watermark": "2026-03-01T06:41:40Z"})
    assert load_state(p)["ratings_watermark"] == "2026-03-01T06:41:40Z"
    assert minus_seconds("2026-03-01T00:05:00Z", 600) == "2026-02-28T23:55:00Z"


def test_merge_latest_is_idempotent_and_never_goes_back_in_time(spark, tmp_path):
    path = tmp_path / "t"
    df1 = spark.createDataFrame([(1, "a", 10), (2, "b", 10), (2, "b2", 11)], "k INT, v STRING, ts INT")
    assert merge_latest(spark, df1, path, "k", "ts")["inserted"] == 2         # duplicate key in one batch -> newest kept
    assert merge_latest(spark, df1, path, "k", "ts") == {"inserted": 0, "updated": 0}   # replay changes nothing
    older = spark.createDataFrame([(2, "stale", 5)], "k INT, v STRING, ts INT")
    merge_latest(spark, older, path, "k", "ts")
    got = {r.k: r.v for r in spark.read.format("delta").load(str(path)).collect()}
    assert got == {1: "a", 2: "b2"}


def test_overlap_window_catches_a_late_update(spark, tmp_path):
    results = {}
    for name, overlap in [("no_overlap", 0), ("overlap", 600)]:
        a = PartnerAPI(data=PartnerData(n_restaurants=300, seed=3), rate=1000).start()
        state, lake = {}, tmp_path / name
        ingest_ratings(spark, Client(a.base_url, TOKEN), lake, state, overlap_s=overlap)
        a.data.late_update(rid=5, seconds_back=60)
        a.data.advance_day(changed=10, new=0)
        ingest_ratings(spark, Client(a.base_url, TOKEN), lake, state, overlap_s=overlap)
        results[name] = spark.read.format("delta").load(str(lake / "silver" / "ratings")).filter("restaurant_id = 5").first().rating
        a.stop()
    assert results["overlap"] == 1.0          # the late value was loaded
    assert results["no_overlap"] != 1.0       # watermark-only missed it


def test_jdbc_incremental_picks_up_new_rows_and_status_changes(spark, tmp_path):
    db, lake, state = tmp_path / "oltp.db", tmp_path / "lake", {}
    make_orders_db(db, n=5_000)
    first = ingest_orders(spark, db, lake, state, num_partitions=3)
    assert first["inserted"] == 5_000 and first["partitions"] == 3
    refunded = simulate_orders_next_day(db, new_orders=1_000, status_changes=50)
    second = ingest_orders(spark, db, lake, state, num_partitions=3)
    assert (second["inserted"], second["updated"]) == (1_000, 50)
    silver = spark.read.format("delta").load(str(lake / "silver" / "orders"))
    assert silver.count() == 6_000
    assert silver.filter(F.col("order_id").isin(refunded) & (F.col("status") == "REFUNDED")).count() == 50


def test_gold_matches_the_source_database(spark, tmp_path, api):
    db, lake, state = tmp_path / "oltp.db", tmp_path / "lake", {}
    make_orders_db(db, n=3_000)
    ingest_ratings(spark, Client(api.base_url, TOKEN), lake, state)
    ingest_orders(spark, db, lake, state)
    g = build_gold(spark, lake).agg(F.sum("delivered_orders").alias("n"), F.round(F.sum("revenue"), 2).alias("rev")).first()
    n, rev = sqlite3.connect(db).execute("SELECT count(*), round(sum(total_amount), 2) FROM orders WHERE status='DELIVERED'").fetchone()
    assert g.n == n and abs(g.rev - rev) < 0.05
