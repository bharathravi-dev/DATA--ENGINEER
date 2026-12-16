"""Chapter 37 solutions for exercises 1-6. Each one checks itself.

    python solutions/solutions.py
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sqlglot  # noqa: E402

from common.reference import build_reference, connect  # noqa: E402
from tools import check_sql  # noqa: E402
from tools.lint_iam import lint  # noqa: E402

results = []


def ok(n: int, msg: str) -> None:
    results.append(n)
    print(f"Exercise {n}: {msg}")


# ---------- 1. a new gold table, written once in BigQuery and checked against DuckDB ----------
RIDER_REF = """
SELECT rider_id, COUNT(*) AS deliveries,
       ROUND(AVG(CASE WHEN epoch(delivered_ts - placed_ts) <= 45 * 60 THEN 1.0 ELSE 0.0 END), 3) AS on_time_rate
FROM silver.orders WHERE status = 'delivered' GROUP BY rider_id
"""
RIDER_BQ = """
SELECT rider_id, COUNT(*) AS deliveries,
       ROUND(AVG(IF(TIMESTAMP_DIFF(delivered_ts, placed_ts, SECOND) <= 45 * 60, 1.0, 0.0)), 3) AS on_time_rate
FROM foodrun_silver.orders WHERE status = 'delivered' GROUP BY rider_id
"""


def ex1() -> None:
    con = connect()
    build_reference(con)
    want = con.execute(RIDER_REF + " ORDER BY rider_id").df()
    sql = check_sql.to_duckdb(RIDER_BQ, "bigquery", {"foodrun_silver.": "silver."})
    got = con.execute(sql + " ORDER BY rider_id").df()
    assert len(got) == 80 and (abs(got.on_time_rate - want.on_time_rate) < 1e-9).all()
    worst = got.sort_values("on_time_rate").iloc[0]
    ok(1, f"rider_on_time matches on {len(got)} riders; worst rider {int(worst.rider_id)} at {worst.on_time_rate:.1%} on time")


# ---------- 2. fix the four mistakes ----------
def ex2() -> None:
    text = (ROOT / "fixtures/common_mistakes_tsql.sql").read_text()
    fixed = (text.replace("ORDER BY dt DESC, event_id DESC", "ORDER BY event_ts DESC, event_id DESC")
                 .replace("ROUND(SUM(s.amount), 2) AS revenue,\n       ROUND(AVG",
                          "ROUND(SUM(CASE WHEN s.status = 'delivered' THEN s.amount END), 2) AS revenue,\n       ROUND(AVG")
                 .replace("/ 60 END", "/ 60.0 END")
                 .replace("RANK() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC)",
                          "ROW_NUMBER() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC, r.restaurant_id)")
                 .replace(" AND s.amount > 1000", ""))
    out = ROOT / "results" / "ex2_fixed_tsql.sql"
    out.parent.mkdir(exist_ok=True)
    out.write_text(fixed)
    res = check_sql.check("fabric", file=str(out.relative_to(ROOT)))
    assert all(not v for v in res.values()), res
    ok(2, "all 4 mistakes fixed; the T-SQL now MATCHes on silver and both gold tables")


# ---------- 3. Athena cost: partitions and columnar formats ----------
def athena_month(analysts: int, queries_per_day: int, scanned_gb: float, days: int = 22, per_tb: float = 5.0) -> float:
    q = analysts * queries_per_day * days
    return q * max(scanned_gb, 0.01) / 1000 * per_tb


def ex3() -> None:
    full_json = athena_month(50, 20, 200)                 # every query scans 200 GB of JSON
    one_day_json = athena_month(50, 20, 200 / 365)        # partition filter: one day of 365
    one_day_parquet = athena_month(50, 20, 200 / 365 * 0.25 * 0.3)  # ~4x smaller, 3 of 10 columns
    assert full_json > 100 * one_day_parquet
    ok(3, f"200 GB JSON scanned in full ${full_json:,.0f}/month -> one dt partition ${one_day_json:,.0f} "
          f"-> plus Parquet + column pruning ${one_day_parquet:,.2f}")


# ---------- 4. least-privilege analyst policy ----------
def analyst_policy(region: str, account: str, bucket: str) -> dict:
    acct = f"{region}:{account}"
    return {"Version": "2012-10-17", "Statement": [
        {"Sid": "QueryInLabWorkgroup", "Effect": "Allow",
         "Action": ["athena:StartQueryExecution", "athena:GetQueryExecution", "athena:GetQueryResults", "athena:StopQueryExecution"],
         "Resource": [f"arn:aws:athena:{acct}:workgroup/foodrun-lab"]},
        {"Sid": "ReadGoldCatalog", "Effect": "Allow", "Action": ["glue:GetDatabase", "glue:GetTable", "glue:GetPartitions"],
         "Resource": [f"arn:aws:glue:{acct}:catalog", f"arn:aws:glue:{acct}:database/foodrun_gold",
                      f"arn:aws:glue:{acct}:table/foodrun_gold/*"]},
        {"Sid": "ReadGoldData", "Effect": "Allow", "Action": ["s3:GetObject"], "Resource": [f"arn:aws:s3:::{bucket}/gold/*"]},
        {"Sid": "WriteOwnResults", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"],
         "Resource": [f"arn:aws:s3:::{bucket}/athena-results/*"]},
        {"Sid": "ListBucket", "Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
         "Resource": [f"arn:aws:s3:::{bucket}"]},
    ]}


def ex4() -> None:
    pol = analyst_policy("ap-south-1", "111122223333", "foodrun-lab-111122223333-ap-south-1")
    assert lint(pol) == []
    raw_readable = any("/raw/" in r for s in pol["Statement"] for r in s["Resource"])
    assert not raw_readable  # analysts never see raw (it may hold PII)
    ok(4, f"analyst policy: {len(pol['Statement'])} statements, 0 lint findings, no access to raw/ or silver/")


# ---------- 5. Snowflake dynamic table cost with the 60-second minimum ----------
def snowflake_month(refresh_seconds: list[float], refreshes_per_day: int, credits_per_hour: float = 1.0,
                    usd_per_credit: float = 3.0, auto_suspend: int = 60) -> float:
    """Each refresh resumes the warehouse: billed max(60 s, run) + auto_suspend idle time,
    unless the next refresh comes before the warehouse suspends (then it simply stays on)."""
    gap = 86400 / refreshes_per_day
    avg_run = sum(refresh_seconds) / len(refresh_seconds)
    if gap <= avg_run + auto_suspend:  # never suspends
        billed_per_day = 86400
    else:
        billed_per_day = refreshes_per_day * (max(60, avg_run) + auto_suspend)
    return billed_per_day / 3600 * credits_per_hour * usd_per_credit * 30


def ex5() -> None:
    runs = [8, 12, 9, 15, 10]  # seconds, from DYNAMIC_TABLE_REFRESH_HISTORY
    hourly = snowflake_month(runs, 24)
    every_minute = snowflake_month(runs, 1440)
    daily = snowflake_month(runs, 1)
    assert daily < hourly < every_minute and math.isclose(every_minute, 2160.0)
    ok(5, f"TARGET_LAG daily ${daily:.2f}, hourly ${hourly:.2f}, 1 minute ${every_minute:,.2f} a month "
          "(the minimum billing and auto-suspend dominate, not the 10 s of work)")


# ---------- 6. partition projection: which prefixes does a query read? ----------
def projected_prefixes(bucket: str, start: date, end: date) -> list[str]:
    days = (end - start).days + 1
    return [f"s3://{bucket}/raw/order_events/dt={(start + timedelta(d)).isoformat()}/" for d in range(days)]


def ex6() -> None:
    p = projected_prefixes("foodrun-lab-x", date(2026, 12, 3), date(2026, 12, 5))
    assert len(p) == 3 and p[0].endswith("dt=2026-12-03/")
    # and prove the WHERE clause on dt survives transpiling, so pruning still happens elsewhere
    sql = "SELECT count(*) FROM foodrun_raw.order_events WHERE dt BETWEEN '2026-12-03' AND '2026-12-05'"
    for d in ["bigquery", "snowflake", "databricks"]:
        assert re.search(r"BETWEEN '2026-12-03' AND '2026-12-05'", sqlglot.transpile(sql, read="athena", write=d)[0])
    # late events: count the events whose dt is after the order's placed date
    con = connect()
    late = con.execute("SELECT COUNT(*) FROM raw.order_events WHERE CAST(dt AS DATE) > CAST(event_ts AS DATE)").fetchone()[0]
    ok(6, f"3 prefixes for 3 days; {late:,} events landed in a later dt= folder, which is why gold groups by placed date")


if __name__ == "__main__":
    for fn in (ex1, ex2, ex3, ex4, ex5, ex6):
        fn()
    (ROOT / "results" / "solutions_summary.json").write_text(json.dumps({"passed": results}))
    print(f"{len(results)}/6 solutions passed")
