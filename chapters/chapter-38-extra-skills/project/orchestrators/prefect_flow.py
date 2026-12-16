"""Prefect 3: the pipeline as a Python FLOW of TASKS. Plain functions with decorators;
retries, caching and logging come from the decorators.

    python orchestrators/prefect_flow.py     # runs locally against a temporary Prefect server
    prefect server start                     # the UI (NOT RUN here)
"""
from __future__ import annotations

import sys
from pathlib import Path

from prefect import flow, get_run_logger, task

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from common.data import write  # noqa: E402
from orchestrators import foodrun_logic as L  # noqa: E402

ATTEMPTS = {"daily_city": 0}


@task
def orders() -> str:
    return str(write(1_000_000))


@task(retries=2, retry_delay_seconds=1)
def daily_city(path: str):
    ATTEMPTS["daily_city"] += 1
    if ATTEMPTS["daily_city"] == 1:   # simulate a flaky warehouse on the first try
        raise ConnectionError("warehouse connection reset")
    return L.daily_city(path)


@task
def top_restaurants(path: str):
    return L.top_restaurants(path)


@task
def check(df) -> None:
    problems = L.check_daily(df)
    if problems:
        raise ValueError("; ".join(problems))


@flow(name="foodrun-daily", log_prints=True)
def foodrun_daily() -> dict:
    log = get_run_logger()
    p = orders()
    d = daily_city.submit(p)        # submit: daily_city and top_restaurants run concurrently
    t = top_restaurants.submit(p)
    check(d.result())
    log.info("daily_city rows=%s", len(d.result()))
    return {"daily_rows": len(d.result()), "top_rows": len(t.result()), "daily_attempts": ATTEMPTS["daily_city"]}


if __name__ == "__main__":
    out = foodrun_daily()
    print(f"prefect: {out}")
