"""Lab 10 (lesson 10): a data contract between the orders team (producer) and its consumers.

1. Today's batch is checked against contract v1: it passes.
2. The app team ships a release that renames a column, sends amounts in paise and adds a new event type.
   The pipeline's contract check stops the batch at the door, with a precise reason for each problem.
3. The producer's CI compares contract versions: calling it 1.1.0 fails; 2.0.0 passes as a new major version.
4. The migration plan: publish v1 and v2 side by side (expand -> migrate -> contract).
"""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import contract as ct
from common import order_events, title

v1 = ct.load(ROOT / "contracts" / "orders_v1.yaml")
cols = [f["name"] for f in v1["schema"]]
ev = order_events(5_000, seed=101, days=1)
df = pd.DataFrame(ev)[cols]
NOW = df["event_time"].max() + pd.Timedelta(minutes=10)

title("1. Today's batch vs contract v1")
problems = ct.validate(df, v1, now=NOW)
print(f"  {len(df):,} rows, violations: {problems or 'none'}")
assert not problems

title("2. The app release nobody told the data team about")
bad = df.copy()
bad = bad.rename(columns={"amount": "amount_inr"})
bad["amount_inr"] = (bad["amount_inr"] * 100).round()          # paise, not rupees
bad.loc[bad.sample(30, random_state=1).index, "type"] = "partially_refunded"
bad.loc[bad.sample(12, random_state=2).index, "city"] = None
bad = pd.concat([bad, bad.head(5)])                            # retry duplicates
for p in ct.validate(bad, v1, now=NOW + pd.Timedelta(minutes=50)):
    print(f"  - {p}")
same_name = bad.rename(columns={"amount_inr": "amount"}).drop_duplicates("event_id")
same_name = same_name[same_name["type"] != "partially_refunded"].dropna()
print("  Had they kept the column name, the unit change is still caught by the range rule:")
for p in ct.validate(same_name, v1, now=NOW):
    print(f"  - {p}")
print("  The batch is quarantined, not loaded: dashboards keep yesterday's correct numbers instead of")
print("  showing revenue 100x too high. The orders team is paged, because they own the contract.")

title("3. Producer CI: compare contract versions before the release ships")
proposed = ct.load(ROOT / "contracts" / "orders_v1_1_proposed.yaml")
ok, msgs = ct.gate(v1, proposed)
print("  v1.0.0 -> v1.1.0:")
for m in msgs:
    print(f"    {m}")
assert not ok
v2 = ct.load(ROOT / "contracts" / "orders_v2.yaml")
ok, msgs = ct.gate(v1, v2)
print("  v1.0.0 -> v2.0.0:")
for m in msgs:
    print(f"    {m}")
assert ok

title("4. Migration: both versions live for a while")
both = pd.DataFrame(ev)[cols]
v2_view = both.rename(columns={"amount": "amount_inr"}).assign(tip=0.0)
print(f"  v1 view valid against v1: {not ct.validate(both, v1, now=NOW)}")
print(f"  v2 view valid against v2: {not ct.validate(v2_view, v2, now=NOW)}")
print("  Week 0: publish orders_v2 next to orders_v1 (expand). Weeks 1-4: consumers move (migrate),")
print("  tracked in the catalog's lineage. Week 5: retire orders_v1 once lineage shows no readers (contract).")
