"""Lab 04: XComs between tasks, Variables and a Connection defined as environment variables."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import api, lib, reset_dag, show_notes, show_tis, trigger, wait_run  # noqa: E402

D = "l04_xcom_variables_connections"
reset_dag(D)
(lib.NOTES / f"{D}_bash.txt").unlink(missing_ok=True)
run = trigger(D, logical_date="2026-03-02T00:00:00Z")
print(f"== run: {wait_run(D, run)['state']} ==")
show_tis(D, run)
print("\n== notes ==")
show_notes(D)
for line in (lib.NOTES / f"{D}_bash.txt").read_text().splitlines():
    print("    BashOperator (Jinja): " + line)
print("\n== the XComs stored in the metadata DB for this run ==")
for t in ["config", "count_orders"]:
    x = api("GET", f"/dags/{D}/dagRuns/{run}/taskInstances/{t}/xcomEntries/return_value")
    print(f"    {t}.return_value = {str(x['value'])[:80]}")
print("\n    Variables/Connections came from AIRFLOW_VAR_* / AIRFLOW_CONN_* env vars (airflow_env.sh): they are NOT")
print(f"    in the DB: GET /variables -> {api('GET', '/variables')['total_entries']} entries. Secrets backends work the same way.")
