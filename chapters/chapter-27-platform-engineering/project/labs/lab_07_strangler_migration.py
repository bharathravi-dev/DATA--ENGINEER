"""Lab 07 (lesson 07): migrating with the strangler pattern: a router, parallel runs, cutover gates, rollback.

Ch 22 lab 07 covered three-level reconciliation for a Hadoop migration. Here the focus is HOW you move
consumers safely, table by table:
1. A routing table decides, per dataset, whether consumers read LEGACY or NEW.
2. Both pipelines run in parallel for N days; daily reconciliation feeds the cutover gate.
3. Cutover happens per dataset only after the gate passes; one dataset fails and stays on legacy.
4. A regression after cutover triggers rollback by flipping the route, not by redeploying.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from common import order_events, title

rnd = random.Random(7)
ev = pd.DataFrame(order_events(30_000, seed=71, days=14))
ev["day"] = ev["event_time"].dt.date


def legacy(day_df):          # the old Hive job's logic (kept as the reference)
    d = day_df[day_df["type"].isin(["delivered", "refunded"])]
    signed = d["amount"].where(d["type"] == "delivered", -d["amount"])
    return d.assign(net=signed).groupby("city")["net"].sum().round(2)


def new_pipeline(day_df, dataset, day_idx):
    out = legacy(day_df)
    if dataset == "restaurant_payouts" and day_idx % 5 == 3:       # timezone bug: some late events land on the next day
        out = out * 0.996
    return out


DATASETS = ["city_revenue", "restaurant_payouts", "rider_kpis"]
ROUTES = {d: "legacy" for d in DATASETS}
GATE = dict(days_required=10, max_rel_diff=0.0005, max_bad_days=0)

title(f"1-2. Parallel run, {ev['day'].nunique()} days (14 days of orders + late events), daily reconciliation")
history = {d: [] for d in DATASETS}
for i, (day, df) in enumerate(sorted(ev.groupby("day"), key=lambda x: x[0])):
    for d in DATASETS:
        a, b = legacy(df), new_pipeline(df, d, i)
        rel = float(((a - b).abs().sum()) / a.abs().sum())
        history[d].append(dict(day=day, rel_diff=rel, ok=rel <= GATE["max_rel_diff"]))
for d in DATASETS:
    h = history[d]
    bad = [x for x in h if not x["ok"]]
    print(f"  {d:<20} days {len(h)}  max diff {max(x['rel_diff'] for x in h):.4%}  bad days {len(bad)}"
          + (f" ({', '.join(str(x['day']) for x in bad)})" if bad else ""))

title("3. Cutover gate, per dataset")
for d in DATASETS:
    h = history[d][-GATE["days_required"]:]
    ok = len(h) >= GATE["days_required"] and sum(not x["ok"] for x in h) <= GATE["max_bad_days"]
    ROUTES[d] = "new" if ok else "legacy"
    print(f"  {d:<20} gate {'PASS -> route to NEW' if ok else 'FAIL -> stays on LEGACY, fix and restart the clock'}")
print(f"  routing table: {ROUTES}")
print("  Consumers read through a view/alias that follows the routing table, so a cutover is a metadata change.")

title("4. A regression after cutover -> rollback by flipping the route")
ROUTES_HISTORY = [dict(ROUTES)]
day15 = ev[ev["day"] == ev["day"].max()]
a = legacy(day15)
b = a.copy()
b.iloc[0] = 0.0                                                   # day 15: new job loses a city partition
rel = float(((a - b).abs().sum()) / a.abs().sum())
print(f"  day 15 city_revenue: new vs legacy diff {rel:.2%} (legacy still runs during the safety period)")
if rel > GATE["max_rel_diff"]:
    ROUTES["city_revenue"] = "legacy"
    ROUTES_HISTORY.append(dict(ROUTES))
    print(f"  ROLLBACK: city_revenue -> legacy in one config change. Routes now {ROUTES}")
print("  Keep legacy running (read-only, cheaper schedule) for a safety period after each cutover; decommission")
print("  only when every dataset has been on NEW for the agreed period and lineage shows no legacy readers.")
assert ROUTES == {"city_revenue": "legacy", "restaurant_payouts": "legacy", "rider_kpis": "new"}
