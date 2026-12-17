"""Lab 02: run a DAG with fan-out/fan-in, a failing task, trigger rules and a branch; look at every task's state."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import reset_dag, show_notes, show_tis, trigger, wait_run  # noqa: E402

D = "l02_dependencies_trigger_rules"
reset_dag(D)
run = trigger(D, logical_date="2026-03-07T00:00:00Z")          # a Saturday
r = wait_run(D, run)
print(f"== run {run}: {r['state']} ==")
show_tis(D, run)
print("\n== what the tasks noted ==")
show_notes(D)
