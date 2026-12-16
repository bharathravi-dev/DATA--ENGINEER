"""Run the pipeline for one business day, locally, the same way the Airflow DAG does.

    python -m pipeline.run --day 2026-12-01                    # all tasks in order
    python -m pipeline.run --day 2026-12-01 --task silver      # one task (what an Airflow task calls)
    python -m pipeline.run --day 2026-12-01 --simulate         # also make that day's source data first

Tasks: bronze_kafka -> bronze_api -> silver -> publish -> dbt_build -> quality -> dashboard.
Each task retries (2 retries, backoff), logs timing and row counts to lake/_runs/,
and a failure sends an alert and stops the run. Every task is safe to rerun.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from pipeline import alerts
from pipeline.common import ROOT, task_log

IST = timezone(timedelta(hours=5, minutes=30))
ORDER = ["bronze_kafka", "bronze_api", "silver", "publish", "dbt_build", "quality", "dashboard"]
_spark = None


def spark():
    global _spark
    if _spark is None:
        from pipeline.common import spark as make
        _spark = make()
    return _spark


def run_now(day: date) -> datetime:
    """The pipeline 'runs' at 06:00 IST the next morning. Fixed, so reruns give the same results."""
    return datetime(day.year, day.month, day.day, 6, 0, tzinfo=IST) + timedelta(days=1)


def simulate(day: date) -> None:
    for script in ["source/app_sim.py", "source/events_producer.py"]:
        subprocess.run([sys.executable, script, "--day", str(day)], cwd=ROOT, check=True)
    time.sleep(3)   # give Debezium a moment to ship the WAL to Kafka


def task(name: str, day: date, run_id: str) -> dict:
    if name == "bronze_kafka":
        from pipeline import bronze_stream
        return bronze_stream.run(spark())
    if name == "bronze_api":
        from pipeline import ingest_api
        return ingest_api.run(spark(), run_now(day))
    if name == "silver":
        from pipeline import silver
        return silver.run(spark())
    if name == "publish":
        from pipeline import publish
        return publish.run(spark())
    if name == "dbt_build":
        env = dict(os.environ, FOODRUN_WAREHOUSE=str(ROOT / "warehouse" / "foodrun.duckdb"),
                   FOODRUN_EXPORTS=str(ROOT / "warehouse" / "exports"), DO_NOT_TRACK="1")
        dbt = Path(sys.executable).with_name("dbt")          # the dbt next to this Python, else PATH
        p = subprocess.run([str(dbt) if dbt.exists() else "dbt", "build", "--profiles-dir", ".", "--quiet", "--no-use-colors"],
                           cwd=ROOT / "warehouse", env=env, capture_output=True, text=True)
        if p.returncode:
            raise RuntimeError("dbt build failed:\n" + (p.stdout + p.stderr)[-1500:])
        return {"dbt": "ok"}
    if name == "quality":
        from pipeline import quality
        return quality.run(day, run_now(day), run_id)
    if name == "dashboard":
        sys.path.insert(0, str(ROOT / "dashboard"))
        import build_dashboard
        return build_dashboard.build(day)
    raise ValueError(f"unknown task {name}")


def run(day: date, tasks: list[str], run_id: str, retries: int = 2) -> None:
    for name in tasks:
        for attempt in range(retries + 1):
            metrics: dict = {"day": str(day), "attempt": attempt + 1}
            try:
                t0 = time.time()
                with task_log(run_id, name, metrics):
                    metrics.update(task(name, day, run_id) or {})
                print(f"[{run_id}] {name:12} ok in {time.time() - t0:5.1f}s  {_short(metrics)}")
                break
            except Exception as e:  # noqa: BLE001
                print(f"[{run_id}] {name:12} FAILED (attempt {attempt + 1}): {str(e)[:300]}")
                retryable = name not in ("quality", "dbt_build")    # bad data won't fix itself on retry
                if attempt == retries or not retryable:
                    alerts.send(f"FoodRun pipeline failed at {name} for {day}",
                                {"run_id": run_id, "task": name, "error": str(e)[:1500],
                                 "rerun": f"python -m pipeline.run --day {day} --task {name}"})
                    raise SystemExit(1) from e
                time.sleep(2 ** attempt)


def _short(m: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in m.items() if k not in ("day", "attempt"))[:160]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", required=True, type=date.fromisoformat)
    ap.add_argument("--task", choices=ORDER)
    ap.add_argument("--simulate", action="store_true", help="write that day's source data first")
    ap.add_argument("--run-id", default=None)
    a = ap.parse_args()
    run_id = a.run_id or f"{a.day:%Y%m%d}-{uuid.uuid4().hex[:6]}"
    if a.simulate:
        simulate(a.day)
    run(a.day, [a.task] if a.task else ORDER, run_id)


if __name__ == "__main__":
    main()
