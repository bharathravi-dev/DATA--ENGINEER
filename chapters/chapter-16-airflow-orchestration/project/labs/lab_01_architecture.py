"""Lab 01: the moving parts of a running Airflow 3: components and their health, the metadata DB, the executor."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import api  # noqa: E402

print("== components (GET /api/v2/monitor/health) ==")
h = api("GET", "/monitor/health")
for k, v in h.items():
    print(f"    {k:16s} {v.get('status')}")
print("    + api-server (answering this request; serves the UI and the Task Execution API workers report to)")

print("\n== configuration ==")
for sec, key in [("core", "executor"), ("core", "parallelism"), ("core", "max_active_tasks_per_dag"),
                 ("core", "max_active_runs_per_dag"), ("database", "sql_alchemy_conn"), ("core", "dags_folder"),
                 ("scheduler", "catchup_by_default")]:
    v = subprocess.run(["airflow", "config", "get-value", sec, key], capture_output=True, text=True).stdout.strip()
    if key in ("sql_alchemy_conn", "dags_folder"):
        v = ".../" + "/".join(v.split("/")[-3:])
    print(f"    [{sec}] {key} = {v}")

print("\n== what the dag-processor parsed ==")
dags = api("GET", "/dags?limit=100")["dags"]
print(f"    {len(dags)} DAGs, import errors: {api('GET', '/importErrors')['total_entries']}")
print(f"    paused at creation: {sum(d['is_paused'] for d in dags)} of {len(dags)}")
v = api("GET", "/version")
print(f"\n    Airflow {v['version']}")
