"""Lab 09 (scenario 9): reduce cloud cost by 30%. A month of FoodRun's (synthetic) billing and job-run data:
find where the money goes, size each saving with the data, and build a plan that reaches 30% without
breaking SLAs. Prices are illustrative ⚠️ VERIFY your provider's rates."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402

from common import title  # noqa: E402

rnd = random.Random(9)
con = duckdb.connect()
jobs = []
for j in range(40):
    jobs.append({"job": f"job_{j:02d}", "team": rnd.choice(["growth", "finance", "ops", "ml"]),
                 "kind": rnd.choices(["batch", "stream", "interactive"], [70, 10, 20])[0],
                 "workers": rnd.choice([4, 8, 8, 16, 32]), "spot": rnd.random() < 0.2,
                 "avg_cpu": rnd.uniform(0.15, 0.85), "runs_per_day": rnd.choice([1, 1, 4, 24]),
                 "hours_per_run": rnd.uniform(0.2, 2.0), "consumers_last_30d": rnd.choice([0, 0, 1, 3, 10, 40])})
for j in jobs:
    if j["kind"] == "stream":
        j["runs_per_day"], j["hours_per_run"] = 1, 24.0
    if j["kind"] == "interactive":
        j["runs_per_day"], j["hours_per_run"], j["idle_share"] = 1, rnd.uniform(8, 24), rnd.uniform(0.4, 0.8)
    j.setdefault("idle_share", 0.0)
con.execute("CREATE TABLE jobs AS SELECT * FROM (SELECT unnest($1, recursive := true))", [jobs])
NODE_HOUR, SPOT_DISCOUNT = 1.2, 0.6          # illustrative $/worker-hour and spot discount ⚠️ VERIFY
con.execute(f"""CREATE VIEW cost AS SELECT *, workers * runs_per_day * hours_per_run * 30 * {NODE_HOUR}
                * (CASE WHEN spot THEN 1 - {SPOT_DISCOUNT} ELSE 1 END) AS compute_usd FROM jobs""")
storage = {"bronze_hot_tb": 180, "silver_tb": 60, "gold_tb": 8, "old_snapshots_tb": 70}
STORAGE_HOT, STORAGE_COOL = 23.0, 10.0        # $/TB-month illustrative ⚠️ VERIFY
storage_usd = sum(storage.values()) * STORAGE_HOT
compute_usd = con.execute("SELECT sum(compute_usd) FROM cost").fetchone()[0]
total = compute_usd + storage_usd

title("1. where the money goes (one month)")
print(f"  compute ${compute_usd:,.0f} ({compute_usd / total:.0%}), storage ${storage_usd:,.0f} ({storage_usd / total:.0%}), total ${total:,.0f}")
print(con.execute("SELECT kind, count(*) jobs, round(sum(compute_usd)) usd FROM cost GROUP BY 1 ORDER BY 3 DESC").df().to_string(index=False))
print(con.execute("SELECT team, round(sum(compute_usd)) usd FROM cost GROUP BY 1 ORDER BY 2 DESC").df().to_string(index=False))
print("  Without tags per team/job you can't do this breakdown: tagging is step zero (Ch 26).")

title("2. size each saving from the data")
s = {}
s["delete jobs nobody reads (0 consumers in 30 days)"] = con.execute("SELECT sum(compute_usd) FROM cost WHERE consumers_last_30d = 0 AND kind = 'batch'").fetchone()[0]
s["auto-terminate idle interactive clusters"] = con.execute("SELECT sum(compute_usd * idle_share) FROM cost WHERE kind = 'interactive'").fetchone()[0]
s["spot workers for batch (on-demand driver)"] = con.execute(f"""SELECT sum(compute_usd * {SPOT_DISCOUNT} * 0.9) FROM cost
    WHERE kind = 'batch' AND NOT spot AND consumers_last_30d > 0""").fetchone()[0]
s["right-size low-CPU batch jobs (halve workers if CPU < 35%)"] = con.execute("""SELECT sum(compute_usd * 0.5) FROM cost
    WHERE kind = 'batch' AND avg_cpu < 0.35 AND consumers_last_30d > 0""").fetchone()[0]
s["hourly jobs that only feed daily reports -> daily"] = con.execute("""SELECT sum(compute_usd * (1 - 1.0 / runs_per_day)) FROM cost
    WHERE kind = 'batch' AND runs_per_day = 24 AND consumers_last_30d BETWEEN 1 AND 3""").fetchone()[0]
s["bronze older than 30 days -> cool tier; expire old snapshots (VACUUM)"] = (storage["bronze_hot_tb"] * 0.8 * (STORAGE_HOT - STORAGE_COOL)
                                                                         + storage["old_snapshots_tb"] * STORAGE_HOT)
for k, v in sorted(s.items(), key=lambda kv: -kv[1]):
    print(f"  ${v:>9,.0f}  {v / total:5.1%}  {k}")
print("  (Savings overlap: spot and right-sizing on the same job don't simply add. Apply in order and recompute.)")

title("3. a plan to reach 30%, cheapest-risk first")
plan, saved = [], 0
order = ["auto-terminate idle interactive clusters", "delete jobs nobody reads (0 consumers in 30 days)",
         "bronze older than 30 days -> cool tier; expire old snapshots (VACUUM)", "spot workers for batch (on-demand driver)",
         "hourly jobs that only feed daily reports -> daily", "right-size low-CPU batch jobs (halve workers if CPU < 35%)"]
for k in order:
    if saved / total >= 0.30:
        break
    saved += s[k] * (0.85 if plan else 1.0)        # discount later items for overlap
    plan.append(k)
    print(f"  + {k:66s} cumulative {saved / total:5.1%}")
print(f"  plan saves about ${saved:,.0f}/month ({saved / total:.0%}); check SLAs after each step; set budgets and alerts so it stays saved")
assert saved / total >= 0.30
