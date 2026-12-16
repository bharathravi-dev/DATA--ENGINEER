"""Dagster: the pipeline as software-defined ASSETS (tables), not tasks.

You declare what should exist (orders -> daily_city -> top_restaurants) and Dagster works out
the order, tracks each materialization with metadata, and runs asset checks after each one.

    python orchestrators/dagster_assets.py        # materializes in-process, no server
    dagster dev -f orchestrators/dagster_assets.py   # the UI with the asset graph (NOT RUN here)
"""
# no "from __future__ import annotations": Dagster reads the type hints at definition time

import sys
from pathlib import Path

import dagster as dg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from common.data import write  # noqa: E402
from orchestrators import foodrun_logic as L  # noqa: E402


@dg.asset(description="Raw FoodRun orders (Parquet)", group_name="foodrun")
def orders() -> str:
    return str(write(1_000_000))


@dg.asset(group_name="foodrun", retry_policy=dg.RetryPolicy(max_retries=2, delay=5))
def daily_city(context: dg.AssetExecutionContext, orders: str):
    df = L.daily_city(orders)
    context.add_output_metadata({"rows": len(df), "revenue_total": float(df.revenue.sum())})
    return df


@dg.asset(group_name="foodrun")
def top_restaurants(orders: str):
    return L.top_restaurants(orders)


@dg.asset_check(asset=daily_city, blocking=True)
def daily_city_is_valid(daily_city) -> dg.AssetCheckResult:
    problems = L.check_daily(daily_city)
    return dg.AssetCheckResult(passed=not problems, metadata={"problems": ", ".join(problems) or "none"})


defs = dg.Definitions(
    assets=[orders, daily_city, top_restaurants],
    asset_checks=[daily_city_is_valid],
    schedules=[dg.ScheduleDefinition(name="foodrun_daily", target=dg.AssetSelection.groups("foodrun"),
                                     cron_schedule="0 7 * * *", execution_timezone="Asia/Kolkata",
                                     default_status=dg.DefaultScheduleStatus.STOPPED)],
)


def run() -> dict:
    res = dg.materialize([orders, daily_city, top_restaurants, daily_city_is_valid], raise_on_error=True,
                         instance=dg.DagsterInstance.ephemeral())
    mats = [e for e in res.all_events if e.event_type_value == "ASSET_MATERIALIZATION"]
    checks = res.get_asset_check_evaluations()
    out = {
        "success": res.success,
        "materialized": [e.asset_key.to_user_string() for e in mats],
        "daily_rows": res.output_for_node("daily_city").shape[0],
        "check_passed": all(c.passed for c in checks),
    }
    print(f"dagster: success={out['success']} materialized={out['materialized']} "
          f"daily_city rows={out['daily_rows']} check passed={out['check_passed']}")
    return out


if __name__ == "__main__":
    run()
