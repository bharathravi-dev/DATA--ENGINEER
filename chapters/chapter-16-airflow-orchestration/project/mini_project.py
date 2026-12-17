"""Chapter 16 mini project driver: operate the FoodRun daily pipeline like an on-call data engineer.

1. backfill 2026-03-01..03-06 (one day has a bad Mumbai file -> quality gate fails, alert fires)
2. fix the file, re-run only the failed day (backfill with reprocess_behavior=failed)
3. trigger 03-07 before its files exist: the deferrable sensor waits in the triggerer; then the files land
4. re-run an already loaded day: nothing changes (idempotent)
5. compare the warehouse with a ground truth computed from the landing files in plain Python
"""
import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import api, lib, reset_dag, runs, show_notes, task_instances, trigger, wait_run  # noqa: E402

D, R = "foodrun_daily_orders", "foodrun_daily_report"
DAYS = [f"2026-03-0{i}" for i in range(1, 8)]


def corrupt(day, city="Mumbai", share=0.3):
    p = lib.LANDING / day / f"orders_{city}.csv"
    rows = list(csv.DictReader(open(p)))
    for r in rows[: int(len(rows) * share)]:
        r["amount"] = "5.00"                            # below min_order_amount: will be rejected
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def backfill(frm, to, behavior):
    b = api("POST", "/backfills", {"dag_id": D, "from_date": f"{frm}T00:00:00Z", "to_date": f"{to}T00:00:00Z",
                                   "reprocess_behavior": behavior, "max_active_runs": 3, "run_backwards": False})
    while api("GET", f"/backfills/{b['id']}")["completed_at"] is None:
        time.sleep(2)
    return b["id"]


def day_states():
    out = {}
    for r in runs(D):
        out[r["logical_date"][:10]] = r["state"]
    return dict(sorted(out.items()))


def truth():
    t = defaultdict(lambda: [0, 0.0])
    for day in DAYS:
        for p in sorted((lib.LANDING / day).glob("orders_*.csv")):
            for r in lib.read_csv(p):
                if r["amount"] >= 50:
                    t[(day, r["city"])][0] += 1
                    t[(day, r["city"])][1] += r["amount"]
    return {k: (v[0], round(v[1], 2)) for k, v in t.items()}


lib.reset_warehouse()
import shutil  # noqa: E402
shutil.rmtree(lib.LANDING, ignore_errors=True)
for d in (D, R):
    reset_dag(d)
# Unpausing makes the scheduler create the run for the latest finished interval (yesterday). This lab has no files for
# yesterday, so that run's deferrable sensor just waits in the triggerer (no worker slot used). Cleaned up at the end.
for day in DAYS[:6]:
    lib.make_landing(day)
corrupt("2026-03-04")

print("== 1. backfill 03-01..03-06 (03-04 has a corrupted Mumbai file) ==")
backfill(DAYS[0], DAYS[5], "none")
print("    run states:", day_states())
bad = [r for r in runs(D) if r["state"] == "failed"][0]["dag_run_id"]
print("    failed run tasks:", {t["task_id"] + (f"[{t['map_index']}]" if t['map_index'] >= 0 else ""): t["state"]
                               for t in task_instances(D, bad)})

print("\n== 2. fix the file upstream, re-run only failed days ==")
lib.make_landing("2026-03-04")
backfill(DAYS[0], DAYS[5], "failed")
print("    run states:", day_states())

print("\n== 3. trigger 03-07 before its files exist ==")
run7 = trigger(D, logical_date="2026-03-07T00:00:00Z")
time.sleep(15)
print("    after 15 s:", {t["task_id"]: t["state"] for t in task_instances(D, run7)})
lib.make_landing("2026-03-07")
print("    files landed ->", wait_run(D, run7)["state"])

print("\n== 4. re-run 03-02 (already loaded) ==")
before = lib.query("SELECT count(*), round(sum(amount), 2) FROM orders")[0]
api("POST", f"/dags/{D}/clearTaskInstances", {"dry_run": False, "only_failed": False, "reset_dag_runs": True,
                                             "start_date": "2026-03-02T00:00:00Z", "end_date": "2026-03-02T23:59:59Z"})
time.sleep(5)
r2 = [r for r in runs(D) if r["logical_date"].startswith("2026-03-02")][0]
print("    re-run state:", wait_run(D, r2["dag_run_id"])["state"])
after = lib.query("SELECT count(*), round(sum(amount), 2) FROM orders")[0]
print(f"    orders table before {before}, after {after}: unchanged = {before == after}")

print("\n== 5. checks ==")
time.sleep(10)
got = {(str(d), c): (n, rev) for d, c, n, rev in lib.query("SELECT order_date, city, orders, revenue FROM daily_city_revenue")}
want = truth()
print(f"    daily_city_revenue rows {len(got)}, expected {len(want)}, all equal: {got == want}")
print(f"    total revenue {sum(v[1] for v in got.values()):,.2f} = truth {sum(v[1] for v in want.values()):,.2f}")
print(f"    report DAG runs (asset-triggered): {len(runs(R))}, states {sorted({r['state'] for r in runs(R)})}")
print("\n== pipeline notes (alerts, quality gates, revenue) ==")
show_notes(D)
print("\n== report DAG ==")
show_notes(R)

for r in runs(D):
    if r["run_type"] == "scheduled" and r["state"] == "running":
        api("PATCH", f"/dags/{D}/dagRuns/{r['dag_run_id']}", {"state": "failed"})
        print(f"\n(cleanup: marked the automatic run for {r['logical_date'][:10]} failed; it was still waiting for files)")
