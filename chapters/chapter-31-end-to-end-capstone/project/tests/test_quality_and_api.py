"""Quality checks against a tiny in-memory warehouse, and the API client's retry and paging."""
import threading
from datetime import date, datetime, timezone

import duckdb
import pytest

from pipeline import ingest_api, quality


@pytest.fixture()
def wh():
    con = duckdb.connect()
    con.execute("CREATE SCHEMA marts")
    con.execute("""CREATE TABLE marts.fct_orders AS SELECT * FROM (VALUES
        (1, DATE '2026-12-01', TIMESTAMP '2026-12-01 15:00:00', 100.0),
        (2, DATE '2026-12-01', TIMESTAMP '2026-12-01 16:00:00', 0.0)) t(order_id, order_date, placed_at, net_revenue)""")
    con.execute("""CREATE TABLE marts.agg_daily_city AS SELECT * FROM (VALUES
        (DATE '2026-11-30', 'Pune', 2), (DATE '2026-12-01', 'Pune', 2)) t(order_date, city, all_orders)""")
    con.execute("CREATE TABLE marts.fct_events AS SELECT 1 AS x, DATE '2026-12-01' AS event_date")
    return con


NOW = datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc)


def by_name(res):
    return {r["check"]: r for r in res}


def test_all_checks_pass_when_source_matches(wh):
    res = by_name(quality.run_checks(date(2026, 12, 1), NOW, wh, source=lambda d: (2, 100.0)))
    assert res["reconcile orders with Postgres"]["passed"]
    assert res["freshness"]["passed"]
    assert res["volume vs trailing mean"]["passed"]


def test_reconcile_and_freshness_fail(wh):
    late = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    res = by_name(quality.run_checks(date(2026, 12, 1), late, wh, source=lambda d: (3, 250.0)))
    assert not res["reconcile orders with Postgres"]["passed"]
    assert not res["freshness"]["passed"]


def test_api_client_retries_429_and_follows_pages(monkeypatch):
    import source.ratings_api as api
    monkeypatch.setattr(api, "ratings", lambda s, u: [{"rating_id": f"r{i}", "order_id": i} for i in range(250)])
    srv = api.serve(0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        rows, retries = ingest_api.fetch_all(f"http://127.0.0.1:{srv.server_port}", api.TOKEN,
                                             datetime(2026, 12, 1, tzinfo=timezone.utc), NOW)
    finally:
        srv.shutdown()
    assert len(rows) == 250 and len({r["rating_id"] for r in rows}) == 250
    assert retries == 1                     # page 2 answered 429 once, then succeeded
