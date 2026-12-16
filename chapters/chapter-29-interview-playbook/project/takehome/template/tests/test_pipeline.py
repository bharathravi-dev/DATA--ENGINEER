import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import pipeline  # noqa: E402


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    subprocess.run([sys.executable, str(ROOT / "src" / "make_sample.py")], check=True)
    path = tmp_path_factory.mktemp("o") / "t.duckdb"
    stats = pipeline.run(ROOT / "sample_data", path)
    return path, stats


def rows(path, sql):
    con = duckdb.connect(str(path), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_counts_add_up(db):
    _, s = db
    assert s["raw"] == s["clean"] + s["quarantined"] + s["duplicates_removed"]
    assert (s["raw"], s["clean"], s["quarantined"], s["duplicates_removed"]) == (9, 4, 3, 2)


def test_latest_update_wins(db):
    path, _ = db
    # order 1 was updated from 250 to 275, so Pune on Dec 1 shows 275
    assert rows(path, "SELECT revenue FROM daily_city_revenue WHERE day='2026-12-01' AND city='Pune'") == [(Decimal("275.00"),)]


def test_ist_day_boundary(db):
    path, _ = db
    # order 2 at 19:00 UTC on Dec 1 is 00:30 IST on Dec 2
    assert rows(path, "SELECT orders FROM daily_city_revenue WHERE day='2026-12-02' AND city='Pune'") == [(1,)]


def test_quarantine_reasons(db):
    path, _ = db
    assert rows(path, "SELECT order_id, reason FROM quarantine ORDER BY order_id") == [
        ("3", "bad_amount"), ("6", "bad_amount"), ("7", "bad_timestamp")]


def test_unknown_restaurant_kept(db):
    path, s = db
    assert s["unknown_restaurant"] == 1


def test_rerun_is_idempotent(db, tmp_path):
    path, _ = db
    before = rows(path, "SELECT * FROM daily_city_revenue ORDER BY 1, 2")
    again = tmp_path / "again.duckdb"
    pipeline.run(ROOT / "sample_data", again)
    pipeline.run(ROOT / "sample_data", again)
    assert rows(again, "SELECT * FROM daily_city_revenue ORDER BY 1, 2") == before
