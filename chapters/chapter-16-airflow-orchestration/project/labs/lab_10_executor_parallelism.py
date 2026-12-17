"""Lab 10: six 3-second tasks under LocalExecutor: parallel, limited by max_active_tasks=2, and by a 1-slot pool."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import api, reset_dag, trigger, wait_run  # noqa: E402

try:
    api("POST", "/pools", {"name": "warehouse_pool", "slots": 1, "description": "one writer at a time"})
except RuntimeError:
    api("PATCH", "/pools/warehouse_pool", {"name": "warehouse_pool", "slots": 1})


def secs(r):
    f = "%Y-%m-%dT%H:%M:%S.%f%z"
    return (datetime.strptime(r["end_date"].replace("Z", "+00:00"), f) - datetime.strptime(r["start_date"].replace("Z", "+00:00"), f)).total_seconds()


for D, desc in [("l10_parallel", "6 tasks, defaults (parallelism 32, max_active_tasks 16)"),
                ("l10_max_active_2", "6 tasks, max_active_tasks=2"),
                ("l10_pool_1_slot", "4 tasks in pool warehouse_pool (1 slot)")]:
    reset_dag(D)
    run = trigger(D, logical_date="2026-03-02T00:00:00Z")
    r = wait_run(D, run)
    print(f"    {desc:58s} -> run took {secs(r):5.1f} s ({r['state']})")
print("\n    Each task sleeps 3 s. Wall time ~ ceil(tasks / allowed concurrency) x 3 s + scheduling overhead.")
