"""Chapter 17 tests: the dbt project parses, builds on a fresh warehouse, its macros compile as expected,
the quality tests catch bad data, and the incremental model matches a full refresh.
Each test module run uses its own DuckDB file under work/test/ so it never touches your lab warehouse."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent.parent
DBT_DIR = HERE / "foodrun_dbt"
DBT = str(Path(sys.executable).parent / "dbt")


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    d = HERE / "work" / "test"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    e = dict(os.environ, DBT_PROFILES_DIR=str(DBT_DIR), FOODRUN_DUCKDB=str(d / "test.duckdb"),
             DBT_SEND_ANONYMOUS_USAGE_STATS="false", DBT_TARGET_PATH=str(d / "target"), DBT_LOG_PATH=str(d / "logs"))
    subprocess.run([sys.executable, str(HERE / "ingest.py"), "day1"], env=e, check=True, capture_output=True)
    return e


def run(env, *args):
    r = subprocess.run([DBT, *args], cwd=DBT_DIR, env=env, capture_output=True, text=True)
    return r.returncode, r.stdout


def q(env, sql):
    con = duckdb.connect(env["FOODRUN_DUCKDB"], read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_parse(env):
    rc, out = run(env, "parse")
    assert rc == 0, out


def test_macro_compiles(env):
    rc, out = run(env, "compile", "--inline", "select {{ cents_to_rupees('amount_cents') }}")
    assert rc == 0, out
    assert "round(cast(amount_cents as decimal(18, 2)) / 100, 2)" in out


def test_build_day1(env):
    rc, out = run(env, "build")
    assert rc == 0, out
    assert q(env, "select count(*) from marts.fct_orders")[0][0] == 3000
    # ephemeral model must not exist in the warehouse
    assert not q(env, "select * from information_schema.tables where table_name = 'int_orders_enriched'")


def test_incremental_day2_matches_full_refresh(env):
    subprocess.run([sys.executable, str(HERE / "ingest.py"), "day2"], env=env, check=True, capture_output=True)
    rc, out = run(env, "build")
    assert rc == 0, out
    inc = q(env, "select order_date, city, revenue from marts.mart_city_daily_revenue order by 1, 2")
    assert q(env, "select count(*), count(*) filter (where status = 'refunded') from marts.fct_orders")[0] == (5000, 25)
    rc, out = run(env, "run", "--select", "fct_orders+", "--full-refresh")
    assert rc == 0, out
    assert inc == q(env, "select order_date, city, revenue from marts.mart_city_daily_revenue order by 1, 2")


def test_snapshot_keeps_history(env):
    rows = q(env, "select city, dbt_valid_to is null from snapshots.restaurants_snapshot where id = 5 order by dbt_valid_from")
    assert rows == [("Pune", False), ("Hyderabad", True)]


def test_bad_data_fails_tests(env):
    subprocess.run([sys.executable, str(HERE / "ingest.py"), "bad"], env=env, check=True, capture_output=True)
    rc, out = run(env, "test", "--select", "stg_orders")
    assert rc != 0
    for name in ["accepted_values_stg_orders", "positive_value_stg_orders", "relationships_stg_orders"]:
        assert name in out
