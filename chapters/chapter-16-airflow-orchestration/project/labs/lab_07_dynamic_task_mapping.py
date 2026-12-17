"""Lab 07: dynamic task mapping: run with 5 cities, then trigger again with 2 via params: the DAG adapts at runtime."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import lib, reset_dag, show_notes, show_tis, trigger, wait_run  # noqa: E402

D = "l07_dynamic_task_mapping"
reset_dag(D)
run = trigger(D, logical_date="2026-03-05T00:00:00Z")
print(f"== run 1 (default params: 5 cities): {wait_run(D, run)['state']} ==")
show_tis(D, run)
show_notes(D)
lib.clear_notes(D)
run2 = trigger(D, logical_date="2026-03-06T00:00:00Z", conf={"cities": ["Pune", "Delhi"]})
print(f"\n== run 2 (conf cities = Pune, Delhi): {wait_run(D, run2)['state']} ==")
show_tis(D, run2)
show_notes(D)
