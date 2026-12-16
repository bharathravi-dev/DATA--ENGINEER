"""Failure drills: break the platform on purpose and watch it recover.

    python ops/drills.py replay        # wipe a silver checkpoint, reprocess all of bronze: numbers don't change
    python ops/drills.py cdc-outage    # pause Debezium, write a day, run: checks block + alert; resume, rerun: caught up
    python ops/drills.py api-outage    # stop the ratings API: retries, then alert; restart, rerun: no gap (watermark)

Each drill prints what happened and ends with the platform healthy again.
Needs the stack (infra/up.sh) and the ratings API running.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
CONNECT = "http://localhost:8083/connectors/foodrun-postgres"


def sh(*args: str, check: bool = True) -> int:
    p = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)
    for line in (p.stdout + p.stderr).splitlines():
        if line.startswith("[") or "PASS" in line or "FAIL" in line or "ALERT" in line or line.startswith("{'day'"):
            print("   ", line)
    if check and p.returncode:
        raise SystemExit(f"command failed: {args}")
    return p.returncode


def wh(sql: str, params=None):
    with duckdb.connect(str(ROOT / "warehouse" / "foodrun.duckdb"), read_only=True) as con:
        return con.execute(sql, params or []).fetchall()


def connector(action: str) -> None:
    req = urllib.request.Request(f"{CONNECT}/{action}", method="PUT")
    urllib.request.urlopen(req, timeout=10).read()
    time.sleep(4)
    state = json.loads(urllib.request.urlopen(f"{CONNECT}/status", timeout=10).read())["connector"]["state"]
    print(f"    connector state: {state}")


def last_day() -> str:
    return str(wh("SELECT max(order_date) FROM marts.fct_orders")[0][0])


def drill_replay() -> None:
    day = last_day()
    before = wh("SELECT count(*), sum(net_revenue) FROM marts.fct_orders")[0]
    print(f"1) warehouse now: {before[0]} orders, ₹{before[1]:,.2f}")
    print("2) delete the silver_orders checkpoint, so silver re-reads ALL of bronze (every CDC event again)")
    shutil.rmtree(ROOT / "lake" / "_checkpoints" / "silver_orders")
    sh("-m", "pipeline.run", "--day", day, "--task", "silver")
    for t in ["publish", "dbt_build"]:
        sh("-m", "pipeline.run", "--day", day, "--task", t)
    after = wh("SELECT count(*), sum(net_revenue) FROM marts.fct_orders")[0]
    print(f"3) warehouse after replay: {after[0]} orders, ₹{after[1]:,.2f}")
    print(f"   identical: {before == after}  (MERGE on order_id + 'only if newer LSN' makes replays harmless)")


def drill_cdc_outage(day: str) -> None:
    print("1) pause the Debezium connector (like a CDC outage)")
    connector("pause")
    print(f"2) the app keeps writing: simulate {day} in Postgres + clickstream to Kafka")
    sh("source/app_sim.py", "--day", day)
    sh("source/events_producer.py", "--day", day)
    print("3) run the pipeline: orders never reached Kafka, so reconciliation must block publishing")
    rc = sh("-m", "pipeline.run", "--day", day, check=False)
    print(f"   pipeline exit code {rc} (1 = stopped at the quality gate, alert sent)")
    print("4) resume the connector: Postgres kept the WAL in the replication slot, nothing is lost")
    connector("resume")
    time.sleep(6)
    print("5) rerun the same day")
    sh("-m", "pipeline.run", "--day", day)


def drill_api_outage(day: str) -> None:
    print("1) stop the ratings API")
    subprocess.run(["pkill", "-f", "source/ratings_api.py"], check=False)
    time.sleep(1)
    rc = sh("-m", "pipeline.run", "--day", day, "--task", "bronze_api", check=False)
    print(f"   bronze_api exit code {rc}: 3 attempts, then an alert; the watermark did not move")
    print("2) restart the API and rerun the task: it asks from the old watermark, so no ratings are skipped")
    subprocess.Popen([sys.executable, "source/ratings_api.py", "--port", "8800"], cwd=ROOT,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    time.sleep(2)
    for t in ["bronze_api", "silver", "publish", "dbt_build", "quality", "dashboard"]:
        sh("-m", "pipeline.run", "--day", day, "--task", t)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "replay":
        drill_replay()
    elif what == "cdc-outage":
        drill_cdc_outage(sys.argv[2] if len(sys.argv) > 2 else "2026-12-08")
    elif what == "api-outage":
        drill_api_outage(sys.argv[2] if len(sys.argv) > 2 else last_day())
    else:
        print(__doc__)
