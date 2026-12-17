"""Lab 06: a TaskFlow DAG: data passed as XComs between @task functions, multiple_outputs, a task group, @task.bash."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import api, reset_dag, show_notes, show_tis, trigger, wait_run  # noqa: E402

D = "l06_taskflow"
reset_dag(D)
run = trigger(D, logical_date="2026-03-04T00:00:00Z")
print(f"== run {wait_run(D, run)['state']} ==")
show_tis(D, run)
show_notes(D)
x = api("GET", f"/dags/{D}/dagRuns/{run}/taskInstances/split/xcomEntries")
print("\n    XCom keys pushed by split (multiple_outputs=True):", sorted(e["key"] for e in x["xcom_entries"]))
