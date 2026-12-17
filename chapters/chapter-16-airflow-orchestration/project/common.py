"""Lab helpers: talk to the local Airflow 3 REST API (started by ./start_airflow.sh) and read FoodRun results."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("FOODRUN_HOME", str(HERE / "work" / "foodrun"))
sys.path.insert(0, str(HERE / "dags"))
import foodrun_lib as lib  # noqa: E402

API = os.environ.get("AIRFLOW_API", "http://localhost:8080/api/v2")


def api(method, path, body=None, retries=10):
    """Call the REST API. 503 = SQLite metadata DB busy (one writer at a time): retry. Postgres in production avoids it."""
    for attempt in range(retries):
        req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                txt = r.read().decode()
                return json.loads(txt) if txt else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:300]
            if e.code == 503 and attempt < retries - 1:
                time.sleep(2)
                continue
            raise RuntimeError(f"{method} {path} -> {e.code}: {detail}") from None


def wait_for_dag(dag_id, timeout=90):
    """Wait until the dag-processor has parsed the file (new DAG files take a few seconds)."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            return api("GET", f"/dags/{dag_id}")
        except RuntimeError:
            time.sleep(2)
    errs = api("GET", "/importErrors").get("import_errors", [])
    raise RuntimeError(f"DAG {dag_id} not found. Import errors: {errs}")


def reset_dag(dag_id):
    """Delete all runs of a DAG (fresh start for a lab) and unpause it."""
    wait_for_dag(dag_id)
    for b in api("GET", f"/backfills?dag_id={dag_id}").get("backfills", []):
        if b["completed_at"] is None:
            api("PUT", f"/backfills/{b['id']}/cancel")
    for r in api("GET", f"/dags/{dag_id}/dagRuns?limit=100").get("dag_runs", []):
        if r["state"] not in ("success", "failed"):
            api("PATCH", f"/dags/{dag_id}/dagRuns/{r['dag_run_id']}", {"state": "failed"})
        api("DELETE", f"/dags/{dag_id}/dagRuns/{r['dag_run_id']}")
    api("PATCH", f"/dags/{dag_id}", {"is_paused": False})
    lib.clear_notes(dag_id)


def pause(dag_id, paused=True):
    api("PATCH", f"/dags/{dag_id}", {"is_paused": paused})


def trigger(dag_id, logical_date=None, conf=None, run_id=None):
    body = {"logical_date": logical_date, "conf": conf or {}}
    if run_id:
        body["dag_run_id"] = run_id
    return api("POST", f"/dags/{dag_id}/dagRuns", body)["dag_run_id"]


def wait_run(dag_id, run_id, timeout=300):
    end = time.time() + timeout
    while time.time() < end:
        r = api("GET", f"/dags/{dag_id}/dagRuns/{run_id}")
        if r["state"] in ("success", "failed"):
            return r
        time.sleep(1.5)
    raise TimeoutError(f"{dag_id} {run_id} still {r['state']}")


def runs(dag_id):
    return sorted(api("GET", f"/dags/{dag_id}/dagRuns?limit=100").get("dag_runs", []),
                  key=lambda r: (r.get("logical_date") or "", r["dag_run_id"]))


def wait_all_runs(dag_id, expected, timeout=600):
    end = time.time() + timeout
    while time.time() < end:
        rs = runs(dag_id)
        if len(rs) >= expected and all(r["state"] in ("success", "failed") for r in rs):
            return rs
        time.sleep(2)
    raise TimeoutError(f"{dag_id}: {[(r['dag_run_id'], r['state']) for r in runs(dag_id)]}")


def task_instances(dag_id, run_id):
    tis = api("GET", f"/dags/{dag_id}/dagRuns/{run_id}/taskInstances?limit=100")["task_instances"]
    return sorted(tis, key=lambda t: (t.get("start_date") or "9", t["task_id"], t.get("map_index", -1)))


def show_tis(dag_id, run_id, indent="    "):
    for t in task_instances(dag_id, run_id):
        mi = f"[{t['map_index']}]" if t.get("map_index", -1) >= 0 else ""
        dur = f"{t['duration']:.1f}s" if t.get("duration") else "-"
        print(f"{indent}{t['task_id'] + mi:28s} {str(t['state']):16s} try {t.get('try_number', 0)}  {dur}")


def show_notes(dag_id, indent="    "):
    for line in lib.read_notes(dag_id):
        print(indent + line[9:])           # drop the clock time: it changes every run
