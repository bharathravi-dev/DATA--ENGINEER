"""Lab 03: unpause two catchup DAGs (start 03-01, end 03-04) and compare logical dates and data intervals.
Also: what the next runs of a cron schedule are."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import pause, reset_dag, runs, show_notes, wait_all_runs  # noqa: E402

for d in ["l03_catchup_trigger", "l03_catchup_interval"]:
    reset_dag(d)                       # unpausing makes the scheduler create the missed runs (catchup=True)
for d in ["l03_catchup_trigger", "l03_catchup_interval"]:
    rs = wait_all_runs(d, 4)
    print(f"== {d}: {len(rs)} runs created by catchup ==")
    for r in rs:
        print(f"    {r['dag_run_id']:42s} {r['run_type']:10s} logical_date={r['logical_date'][:16]} state={r['state']}")
    print("  task saw:")
    show_notes(d, indent="    ")
    pause(d)
print()
out = subprocess.run(["airflow", "dags", "next-execution", "l03_schedule_examples_cron", "-n", "3"], capture_output=True, text=True)
print("== next 3 runs of '30 6 * * 1-5' in Asia/Kolkata (airflow dags next-execution) ==")
for line in out.stdout.strip().splitlines():
    print("   ", line)
print("    (times are UTC: 06:30 IST = 01:00 UTC; the DAG is paused, these are the slots it would use once unpaused)")
