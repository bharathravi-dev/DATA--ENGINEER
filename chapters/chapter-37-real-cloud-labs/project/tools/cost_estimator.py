"""Estimate what the FoodRun lab costs on each platform, before you create anything.

Two numbers matter for a learner:
  1. the cost of doing the lab as designed (N pipeline runs a month, then teardown)
  2. the cost of FORGETTING something that bills by the hour

Usage: python tools/cost_estimator.py [--runs 20] [--raw-mb 14] [--glue-minutes 3]
Writes results/cost_estimate.md and results/cost_estimate.json.
Every unit price comes from tools/prices.yaml, with its source and whether it was verified.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
P = yaml.safe_load((ROOT / "tools" / "prices.yaml").read_text())


def v(cloud: str, key: str) -> float:
    return float(P[cloud][key]["value"])


def aws_run(raw_mb: float, glue_minutes: float) -> dict:
    glue = 2 * max(1.0, glue_minutes) / 60 * v("aws", "glue_flex_dpu_hour")          # 2 DPU, Flex
    # 2 inserts read silver+restaurants (~raw size as Parquet is smaller; use raw as an upper bound),
    # 2 deletes and 1 count hit the 10 MB minimum
    scanned_mb = 2 * max(v("aws", "athena_min_mb"), raw_mb) + 3 * v("aws", "athena_min_mb")
    athena = scanned_mb / 1e6 * v("aws", "athena_per_tb")
    sfn = 12 / 1000 * v("aws", "sfn_per_1000_transitions")
    return {"Glue (2 DPU Flex)": glue, "Athena": athena, "Step Functions": sfn}


def gcp_run(raw_mb: float, runs: int) -> dict:
    # 3 statements each read about the raw size; the first 1 TiB a month is free
    tib = 3 * max(10, raw_mb) / 1024 / 1024 * runs
    billable = max(0.0, tib - v("gcp", "bq_free_tib"))
    return {"BigQuery queries": billable * v("gcp", "bq_per_tib") / runs, "Workflows": 0.0}


def azure_run(dt_folders: int) -> dict:
    activity_runs = dt_folders + 1  # one Copy per folder + the ForEach
    adf_orch = activity_runs / 1000 * v("azure", "adf_per_1000_activity_runs")
    # each Copy: 2 DIU, billed with a 1 minute minimum
    adf_move = dt_folders * 2 * (1 / 60) * v("azure", "adf_diu_hour")
    return {"ADF orchestration": adf_orch, "ADF copy (DIU)": adf_move, "Fabric warehouse (trial)": 0.0}


def snowflake_run(minutes: float = 2.0) -> dict:
    # billed: the run (60 s minimum) plus the 60 s the warehouse idles before AUTO_SUSPEND
    credits = (max(minutes * 60, v("snowflake", "min_seconds_per_resume")) + 60) / 3600 * v("snowflake", "xs_credits_per_hour")
    return {"XS warehouse": credits * v("snowflake", "credit_usd")}


def storage_month(raw_mb: float) -> dict:
    gb = raw_mb * 2.5 / 1000  # raw + silver + gold + query results, generous
    return {"aws": gb * v("aws", "s3_gb_month"), "gcp": gb * v("gcp", "gcs_gb_month"),
            "azure": gb * v("azure", "adls_gb_month"), "snowflake": gb / 1000 * v("snowflake", "storage_tb_month")}


def forgotten() -> list[tuple[str, str, float]]:
    """(platform, what was left running, USD per 30 days)."""
    h = 24 * 30
    sf = v("snowflake", "credit_usd") * v("snowflake", "xs_credits_per_hour")
    return [
        ("AWS", "NAT gateway left in a lab VPC (before data transfer)", v("aws", "nat_gateway_hour") * h),
        ("AWS", "Redshift Serverless with the 4 RPU base, idle", 0.0),
        ("AWS", "Redshift Serverless hit by a dashboard every 5 min (60 s minimum each, 4 RPU)",
         12 * 24 * 30 * 60 / 3600 * 4 * v("aws", "redshift_rpu_hour")),
        ("GCP", "Cloud Composer 3 small environment (ASSUMED idle DCUs)",
         v("gcp", "composer3_small_idle_dcu") * h * v("gcp", "composer3_dcu_hour")),
        ("Azure", "Paid Fabric F2 capacity never paused", v("azure", "fabric_f2_hour") * h),
        ("Azure", "Azure Databricks all-purpose cluster with no auto-termination (ASSUMED rate)",
         v("azure", "databricks_cluster_hour") * h),
        ("Snowflake", "Dynamic table with TARGET_LAG = '1 hour' (60 s minimum + 60 s auto-suspend per refresh)",
         24 * 30 * (60 + 60) / 3600 * sf),
        ("Snowflake", "Dynamic table with TARGET_LAG = '1 minute' (warehouse never suspends)", h * sf),
        ("Databricks Free", "anything", 0.0),
    ]


def estimate(runs: int, raw_mb: float, glue_minutes: float, dt_folders: int = 8) -> dict:
    st = storage_month(raw_mb)
    per_run = {
        "AWS": aws_run(raw_mb, glue_minutes),
        "GCP": gcp_run(raw_mb, runs),
        "Azure + Fabric trial": azure_run(dt_folders),
        "Databricks Free Edition": {"serverless (free, fair-use quota)": 0.0},
        "Snowflake trial": snowflake_run(),
    }
    storage = {"AWS": st["aws"], "GCP": st["gcp"], "Azure + Fabric trial": st["azure"],
               "Databricks Free Edition": 0.0, "Snowflake trial": st["snowflake"]}
    rows = []
    for k, parts in per_run.items():
        run_cost = sum(parts.values())
        rows.append({"platform": k, "per_run": run_cost, "month": run_cost * runs + storage[k],
                     "parts": parts, "storage_month": storage[k]})
    return {"runs": runs, "raw_mb": raw_mb, "rows": rows,
            "forgotten": [{"platform": a, "what": b, "usd_30_days": c} for a, b, c in forgotten()]}


def to_markdown(e: dict) -> str:
    out = [f"# FoodRun lab cost estimate ({e['runs']} runs a month, {e['raw_mb']:.0f} MB raw)", "",
           f"Unit prices: tools/prices.yaml (retrieved {P['retrieved']}). Rows that use an unverified price are estimates.", "",
           "| Platform | Per run | Month (runs + storage) | Biggest part |", "|---|---:|---:|---|"]
    for r in e["rows"]:
        big = max(r["parts"].items(), key=lambda kv: kv[1])
        out.append(f"| {r['platform']} | ${r['per_run']:.4f} | ${r['month']:.2f} | {big[0]} |")
    out += ["", "## What it costs to forget something (30 days)", "", "| Platform | Left running | USD / 30 days |", "|---|---|---:|"]
    for f in sorted(e["forgotten"], key=lambda x: -x["usd_30_days"]):
        out.append(f"| {f['platform']} | {f['what']} | ${f['usd_30_days']:,.2f} |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--raw-mb", type=float, default=14.0)
    ap.add_argument("--glue-minutes", type=float, default=3.0)
    a = ap.parse_args()
    e = estimate(a.runs, a.raw_mb, a.glue_minutes)
    md = to_markdown(e)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "cost_estimate.md").write_text(md)
    (ROOT / "results" / "cost_estimate.json").write_text(json.dumps(e, indent=2))
    print(md)


if __name__ == "__main__":
    main()
