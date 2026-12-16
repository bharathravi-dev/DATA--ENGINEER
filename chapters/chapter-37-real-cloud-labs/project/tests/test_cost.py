from tools.cost_estimator import estimate


def test_lab_is_cheap_everywhere():
    e = estimate(runs=20, raw_mb=14, glue_minutes=3)
    months = {r["platform"]: r["month"] for r in e["rows"]}
    gcp = next(r for r in e["rows"] if r["platform"] == "GCP")
    assert gcp["per_run"] == 0.0  # queries fit inside the BigQuery free tier; only GCS storage costs
    assert months["Databricks Free Edition"] == 0.0
    assert all(m < 5 for m in months.values()), months


def test_forgetting_costs_more_than_doing():
    e = estimate(runs=20, raw_mb=14, glue_minutes=3)
    worst = max(e["forgotten"], key=lambda f: f["usd_30_days"])
    assert worst["platform"] == "Snowflake" and "1 minute" in worst["what"]
    assert worst["usd_30_days"] > 100 * max(r["month"] for r in e["rows"])


def test_bigger_data_leaves_free_tier():
    e = estimate(runs=20, raw_mb=50_000, glue_minutes=3)
    assert {r["platform"]: r["month"] for r in e["rows"]}["GCP"] > 0
