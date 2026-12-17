"""Lab 11: asset-scheduled DAG: the consumer waits for BOTH assets (REVENUE & RATINGS) to be updated."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import lib, reset_dag, runs, show_notes, trigger, wait_run  # noqa: E402

lib.clear_notes("l11_assets")
for d in ["l11_producer_revenue", "l11_producer_ratings", "l11_consumer_dashboard"]:
    reset_dag(d)
wait_run("l11_producer_revenue", trigger("l11_producer_revenue", logical_date="2026-03-02T00:00:00Z"))
time.sleep(10)
print(f"== after the revenue producer: consumer runs = {len(runs('l11_consumer_dashboard'))} (waiting for ratings too) ==")
wait_run("l11_producer_ratings", trigger("l11_producer_ratings", logical_date="2026-03-02T00:00:00Z"))
for _ in range(30):
    rs = runs("l11_consumer_dashboard")
    if rs and rs[-1]["state"] in ("success", "failed"):
        break
    time.sleep(2)
rs = runs("l11_consumer_dashboard")
print(f"== after the ratings producer: consumer runs = {len(rs)}, run_type={rs[-1]['run_type']}, state={rs[-1]['state']} ==")
show_notes("l11_assets")
