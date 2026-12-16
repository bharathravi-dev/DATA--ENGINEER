"""End-to-end checks on a real run (stack up, run_demo.sh done). Skipped otherwise."""
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse" / "foodrun.duckdb"
pytestmark = pytest.mark.e2e


def pg():
    psycopg = pytest.importorskip("psycopg")
    from pipeline.common import PG_DSN
    try:
        return psycopg.connect(PG_DSN, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("Postgres not running")


@pytest.fixture(scope="module")
def wh():
    if not DB.exists():
        pytest.skip("no warehouse yet: run ./run_demo.sh")
    with duckdb.connect(str(DB), read_only=True) as con:
        yield con


def test_every_order_in_postgres_is_in_the_warehouse_with_the_same_status(wh):
    with pg() as con:
        src = dict(con.execute("SELECT order_id, status FROM orders").fetchall())
    dst = dict(wh.execute("SELECT order_id, status FROM marts.fct_orders").fetchall())
    assert src == dst


def test_customer_history_matches_moves(wh):
    with pg() as con:
        current = dict(con.execute("SELECT customer_id, city FROM customers").fetchall())
    dim = dict(wh.execute("SELECT customer_id, city FROM marts.dim_customer WHERE is_current").fetchall())
    assert dim == current
    assert wh.execute("SELECT count(*) FROM marts.dim_customer WHERE NOT is_current").fetchone()[0] > 0


def test_latest_checks_passed_and_dashboard_exists(wh):
    day = wh.execute("SELECT max(business_day) FROM ops.dq_results").fetchone()[0]
    failed = wh.execute("SELECT count(*) FROM ops.dq_results WHERE business_day = ? AND NOT passed AND severity = 'error'",
                        [day]).fetchone()[0]
    assert failed == 0
    assert (ROOT / "results" / "foodrun_ops_dashboard.html").exists()
