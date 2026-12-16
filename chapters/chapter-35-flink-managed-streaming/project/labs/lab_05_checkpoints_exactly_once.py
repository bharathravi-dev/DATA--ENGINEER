"""Lab 05: checkpoints, a crash, a savepoint and exactly-once output, on a real Flink cluster.

Runs jobs/orders_pipeline.sql (Flink SQL) on the Docker session cluster (1 JobManager, 2 TaskManagers):
1. Produce the first 60% of events, submit the job, let it checkpoint every 5 s
2. Kill a TaskManager container mid-stream while more events arrive: the job restarts from the last
   checkpoint and replays from the checkpointed Kafka offsets
3. Stop the job with a savepoint, produce the rest of the events, start a new job from the savepoint
4. Check the output topics with a read_committed consumer: every input event exactly once, no duplicate
   window rows; a read_uncommitted consumer also sees records from aborted transactions
Needs infra/up.sh. DOCKER / DOCKER_COMPOSE env vars if docker needs sudo.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, consume_all, make_events, parse_ts, produce, recreate_topics  # noqa: E402

REST = "http://localhost:8081"
DOCKER = os.environ.get("DOCKER", "docker").split()
DC = os.environ.get("DOCKER_COMPOSE", "docker compose").split() + ["-f", str(ROOT / "infra" / "docker-compose.yml")]


def rest(path, body=None):
    req = urllib.request.Request(REST + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or b"{}")


def running_job(name="foodrun-orders"):
    for j in rest("/jobs/overview")["jobs"]:
        if j["name"] == name and j["state"] in ("RUNNING", "RESTARTING", "CREATED", "INITIALIZING"):
            return j
    return None


def submit(savepoint: str | None = None) -> str:
    sql = (ROOT / "jobs" / "orders_pipeline.sql").read_text()
    if savepoint:
        sql = f"SET 'execution.state-recovery.path' = '{savepoint}';\n" + sql
    r = subprocess.run(DC + ["exec", "-T", "jobmanager", "bash", "-c", "cat > /tmp/job.sql && ./bin/sql-client.sh -f /tmp/job.sql"],
                       input=sql.encode(), capture_output=True)
    if b"[ERROR]" in r.stdout or r.returncode:
        raise RuntimeError(r.stdout.decode()[-2000:])
    for _ in range(60):
        j = running_job()
        if j and j["state"] == "RUNNING":
            return j["jid"]
        time.sleep(1)
    raise RuntimeError("job did not start")


def wait_checkpoints(jid, at_least: int, timeout=90) -> int:
    for _ in range(timeout):
        c = rest(f"/jobs/{jid}/checkpoints")["counts"]["completed"]
        if c >= at_least:
            return c
        time.sleep(1)
    raise RuntimeError("checkpoints not completing")


def busy_taskmanager(jid) -> str:
    """Container name of a TaskManager that runs this job's tasks (slot sharing may put all of them on one)."""
    v = rest(f"/jobs/{jid}")["vertices"][0]["id"]
    tms = rest(f"/jobs/{jid}/vertices/{v}/taskmanagers")["taskmanagers"]
    return tms[0]["endpoint"].split(".")[0]


def restarts(jid) -> int:
    m = rest(f"/jobs/{jid}/metrics?get=numRestarts")
    return int(float(m[0]["value"])) if m else 0


def wait_caught_up(n_expected: int, timeout=120):
    """Wait until orders_out (committed) holds n_expected records."""
    for _ in range(timeout // 3):
        if len(consume_all("orders_out", timeout_ms=1500)) >= n_expected:
            return True
        time.sleep(3)
    return False


def python_windows(events, upto_ts):
    """Windows the job must have emitted: those that end before the final watermark (max ts - 10 min)."""
    wins = defaultdict(lambda: [0, 0.0])
    for e in events:
        if e["type"] == "placed":
            t = parse_ts(e["ts"])
            ws = t - timedelta(minutes=t.minute % 5, seconds=t.second, microseconds=t.microsecond)
            if ws + timedelta(minutes=5) <= upto_ts:
                wins[(ws.strftime("%Y-%m-%d %H:%M:%S"), e["city"])][0] += 1
                wins[(ws.strftime("%Y-%m-%d %H:%M:%S"), e["city"])][1] += e["amount"]
    return wins


def main(quiet: bool = False) -> dict:
    log = (lambda *a: None) if quiet else print
    j = running_job()
    if j:
        rest(f"/jobs/{j['jid']}/stop", {"drain": False})
        time.sleep(3)
    events = make_events()
    a, b = int(len(events) * 0.6), int(len(events) * 0.8)
    recreate_topics("orders_in", "orders_out", "city_5min")

    produce("orders_in", events[:a])
    jid = submit()
    done = wait_checkpoints(jid, 2)
    log(f"1) produced {a} events, job {jid[:8]} running with 2 TaskManagers; {done} checkpoints completed")

    # produce the next 20% slowly (about 10 s) and kill a TaskManager in the middle, so the crash
    # lands while Kafka transactions are open
    feeder = threading.Thread(target=lambda: [produce("orders_in", events[i:min(i + 20, b)]) or time.sleep(1)
                                              for i in range(a, b, 20)])
    tm = busy_taskmanager(jid)
    feeder.start()
    time.sleep(4)
    subprocess.run(DOCKER + ["kill", tm], check=True, capture_output=True)
    t0 = time.time()
    feeder.join()
    for _ in range(90):
        j = running_job()
        if j and j["state"] == "RUNNING" and restarts(jid) >= 1 and \
                rest(f"/jobs/{jid}")["vertices"][0]["status"] == "RUNNING":
            break
        time.sleep(1)
    n_restart = restarts(jid)
    log(f"2) killed {tm} (it ran the job's tasks) while producing {b - a} more events: job restarted {n_restart} time(s) from the last checkpoint, "
        f"running again after {time.time() - t0:.0f} s on the surviving TaskManager")
    subprocess.run(DOCKER + ["start", tm], check=True, capture_output=True)
    wait_caught_up(b)
    wait_checkpoints(jid, rest(f"/jobs/{jid}/checkpoints")["counts"]["completed"] + 1)

    trig = rest(f"/jobs/{jid}/stop", {"drain": False, "targetDirectory": "file:///savepoints"})["request-id"]
    for _ in range(60):
        st = rest(f"/jobs/{jid}/savepoints/{trig}")
        if st["status"]["id"] == "COMPLETED":
            break
        time.sleep(1)
    sp = st["operation"]["location"]
    log(f"3) stopped with savepoint {sp.replace('file:', '')}")
    produce("orders_in", events[b:])
    jid2 = submit(savepoint=sp)
    log(f"   produced the last {len(events) - b} events while it was down; new job {jid2[:8]} restored from the savepoint")
    caught = wait_caught_up(len(events))
    wait_checkpoints(jid2, 2)
    time.sleep(6)

    out = consume_all("orders_out")
    out_all = consume_all("orders_out", committed_only=False)
    wins = consume_all("city_5min")
    sent = Counter(e["event_id"] for e in events)
    got = Counter(o["event_id"] for o in out)
    exactly_once = got == sent
    max_ts = max(parse_ts(e["ts"]) for e in events)
    py = python_windows(events, max_ts - timedelta(minutes=10))
    keys = Counter((w["window_start"], w["city"]) for w in wins)
    fl = {(w["window_start"], w["city"]): [w["orders"], w["revenue"]] for w in wins}
    win_ok = set(fl) == set(py) and all(fl[k][0] == py[k][0] and abs(fl[k][1] - py[k][1]) < 0.01 for k in py)
    res = {"caught_up": caught, "restarts": n_restart, "exactly_once": exactly_once,
           "dup_windows": sum(v - 1 for v in keys.values()), "windows_ok": win_ok,
           "uncommitted_extra": len(out_all) - len(out)}
    log(f"4) orders_out (read_committed): {len(out)} records for {len(events)} input events "
        f"(the input itself has {len(events) - len(sent)} duplicate sends, kept as sent); each input exactly once: {exactly_once}")
    log(f"   orders_out (read_uncommitted): {len(out_all)} records, {len(out_all) - len(out)} more: rows written by "
        "transactions that were aborted at the crash and replayed")
    log(f"   city_5min: {len(wins)} window rows, duplicate windows: {res['dup_windows']}; "
        f"equal to Python for every window closed by the final watermark: {win_ok}")
    return res


if __name__ == "__main__":
    r = main()
    sys.exit(0 if r["exactly_once"] and r["windows_ok"] and r["dup_windows"] == 0 else 1)
