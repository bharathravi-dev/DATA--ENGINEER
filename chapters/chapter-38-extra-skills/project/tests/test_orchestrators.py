import os


def test_dagster_assets_and_check():
    from orchestrators.dagster_assets import run
    out = run()
    assert out["success"] and out["check_passed"] and out["daily_rows"] == 150
    assert out["materialized"] == ["orders", "daily_city", "top_restaurants"]


def test_prefect_retries_flaky_task(tmp_path):
    os.environ.setdefault("PREFECT_HOME", str(tmp_path / "prefect"))
    from orchestrators.prefect_flow import foodrun_daily
    out = foodrun_daily()
    assert out == {"daily_rows": 150, "top_rows": 15, "daily_attempts": 2}


def test_sqlmesh_plan_and_change_categories():
    from orchestrators.sqlmesh_demo import run
    out = run()
    assert out["new"] == ["daily_city", "orders", "top_restaurants"]
    assert out["categories"] == {"top_restaurants": "BREAKING", "daily_city": "NON_BREAKING"}
