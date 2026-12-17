"""Lab 09: backfill five days twice through the REST API (same as `airflow backfill create`), for a non-idempotent
and an idempotent DAG, and count the rows."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import api, lib, reset_dag, runs, show_notes  # noqa: E402

lib.reset_warehouse()
for D in ["l09_append", "l09_partition"]:
    reset_dag(D)                                  # deletes old runs and UNPAUSES: backfill runs stay queued on a paused DAG
    for attempt, behavior in [(1, "none"), (2, "completed")]:
        b = api("POST", "/backfills", {"dag_id": D, "from_date": "2026-03-01T00:00:00Z", "to_date": "2026-03-05T00:00:00Z",
                                       "reprocess_behavior": behavior, "max_active_runs": 2, "run_backwards": False})
        while api("GET", f"/backfills/{b['id']}")["completed_at"] is None:     # the scheduler marks it done
            time.sleep(2)
        print(f"== {D}: backfill {attempt} (reprocess_behavior={behavior}) id={b['id']} ==")
    show_notes(D)
    total = lib.query("SELECT count(*) FROM orders WHERE city LIKE ?", [f"%|{D}"])[0][0]
    print(f"    {D}: {total} rows in the table for 5 days x 300 orders (expected 1500)\n")
print("    run types:", sorted({r['run_type'] for r in runs('l09_partition')}))
