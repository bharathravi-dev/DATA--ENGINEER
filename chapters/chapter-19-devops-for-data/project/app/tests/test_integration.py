"""Integration test against a real Postgres. Skipped unless FOODRUN_DSN is set (CI starts Postgres as a service)."""

import os
from decimal import Decimal

import pytest

from foodrun_etl.cli import main

DSN = os.environ.get("FOODRUN_DSN")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not DSN, reason="FOODRUN_DSN not set")]


def test_load_is_idempotent(tmp_path):
    import psycopg

    from foodrun_etl.db import fetch

    with psycopg.connect(DSN) as con:
        con.execute("DROP TABLE IF EXISTS daily_city_revenue")
    f = tmp_path / "o.csv"
    f.write_text(
        "order_id,city,amount,status,ordered_at\n1,Pune,10.00,delivered,2026-03-01T10:00:00\n"
        "2,Pune,5.25,delivered,2026-03-01T11:00:00\n3,Delhi,7,delivered,2026-03-02T09:00:00\n"
    )
    assert main(["--input", str(f), "--dsn", DSN]) == 0
    first = fetch(DSN)
    assert main(["--input", str(f), "--dsn", DSN]) == 0
    expected = [("2026-03-01", "Pune", 2, Decimal("15.25")), ("2026-03-02", "Delhi", 1, Decimal("7.00"))]
    assert fetch(DSN) == first == expected
