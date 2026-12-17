"""Checked solutions for Chapter 25 exercises 1, 3, 5, 8, 9, 10, 13 and 14 (see 14-solutions.md)."""
import copy
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import duckdb
import numpy as np
import pandas as pd
import yaml

import contract as ct
import mesh_policy as mp
import semantic
from common import CITIES, TEST_RESTAURANTS, WORK, order_events, restaurants, true_net_revenue


def ex(n, text):
    print(f"\n-- Exercise {n}: {text}")


# 1 ------------------------------------------------------------------------------------------------
ex(1, "speed layer with refunds but still no QA exclusion: the gap is exactly QA revenue")
NOW, MID, D2 = datetime(2026, 3, 2, 20), datetime(2026, 3, 2), date(2026, 3, 2)
events = order_events(60_000, seed=11)
seen = [e for e in events if e["ingest_time"] <= NOW]
speed = sum({"delivered": e["amount"], "refunded": -e["amount"]}.get(e["type"], 0)
            for e in seen if e["ingest_time"] >= MID and e["event_time"].date() == D2)
truth = sum(true_net_revenue(seen, D2).values())
qa = sum({"delivered": e["amount"], "refunded": -e["amount"]}.get(e["type"], 0)
         for e in seen if e["event_time"].date() == D2 and e["restaurant_id"] in TEST_RESTAURANTS)
print(f"  speed {speed:,.2f}  truth {truth:,.2f}  gap {speed - truth:,.2f}  QA revenue {qa:,.2f}")
assert abs((speed - truth) - qa) < 0.05

# 3 ------------------------------------------------------------------------------------------------
ex(3, "reject orders for unknown restaurants; reconciliation still balances")
evs = order_events(5_000, seed=21, days=1)
for e in evs[:17]:
    e["restaurant_id"] = 999                                     # not in the restaurants dimension
con = duckdb.connect()
con.register("raw", pd.DataFrame(evs))
con.register("dim", pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]))
con.execute("CREATE TABLE bronze AS SELECT * FROM raw")
con.execute("""CREATE TABLE rejects AS SELECT b.*, 'unknown_restaurant' AS reason FROM bronze b
               ANTI JOIN dim USING (restaurant_id)""")
con.execute("CREATE TABLE silver AS SELECT b.* FROM bronze b SEMI JOIN dim USING (restaurant_id)")
b, r, s = (con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["bronze", "rejects", "silver"])
print(f"  bronze {b} = rejects {r} + silver {s}")
assert b == r + s and r == 17

# 5 ------------------------------------------------------------------------------------------------
ex(5, "a restaurants.menu_items product that passes every policy")
menu = yaml.safe_load("""
name: menu_items
domain: restaurants
version: 1.0.0
owner: restaurant-platform-data
contact: "#restaurant-data"
description: Current menu item per restaurant with price and veg flag; SCD2 history in menu_items_history.
classification: internal
inputs: []
output_port:
  format: delta
  location: catalog.restaurants.menu_items
  columns:
    - {name: item_id, type: bigint, pii: false}
    - {name: restaurant_id, type: bigint, pii: false}
    - {name: item_name, type: string, pii: false}
    - {name: price, type: "decimal(8,2)", pii: false}
    - {name: is_veg, type: boolean, pii: false}
slo: {freshness_minutes: 60, completeness_pct: 99.9}
""")
issues = mp.check_product(menu)
print(f"  issues: {issues or 'none'}")
assert issues == []

# 8 ------------------------------------------------------------------------------------------------
ex(8, "delete in Delta and Iceberg, then time travel to before the delete")
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from pyiceberg.catalog.sql import SqlCatalog

base = WORK / "sol08"
shutil.rmtree(base, ignore_errors=True)
(base / "wh").mkdir(parents=True)
tbl = pa.table({"order_id": list(range(1, 101)), "city": [CITIES[i % 6] for i in range(100)]})
write_deltalake(str(base / "delta"), tbl)
dt = DeltaTable(str(base / "delta"))
dt.delete("city = 'Pune'")
after_d = DeltaTable(str(base / "delta")).to_pyarrow_dataset().count_rows()
before_d = DeltaTable(str(base / "delta"), version=0).to_pyarrow_dataset().count_rows()
cat = SqlCatalog("s", uri=f"sqlite:///{base}/cat.db", warehouse=f"file://{base / 'wh'}")
cat.create_namespace("f")
it = cat.create_table("f.o", schema=tbl.schema)
it.append(tbl)
snap = it.current_snapshot().snapshot_id
it.delete(delete_filter="city == 'Pune'")
it = cat.load_table("f.o")
after_i = it.scan().to_arrow().num_rows
before_i = it.scan(snapshot_id=snap).to_arrow().num_rows
print(f"  Delta: {before_d} -> {after_d}   Iceberg: {before_i} -> {after_i}")
assert (before_d, after_d) == (before_i, after_i) == (100, 83)

# 9 ------------------------------------------------------------------------------------------------
ex(9, "SUM and COUNT roll up; AVG doesn't")
rng = np.random.default_rng(9)
n = 200_000
raw = pd.DataFrame({"minute": rng.integers(0, 1440, n), "city": rng.choice(CITIES, n),
                    "amount": rng.lognormal(6, 0.6, n)})
raw.loc[raw["minute"] < 60, "amount"] *= 3                       # late-night orders are bigger and rarer
raw = raw[~((raw["minute"] < 60) & (rng.random(n) < 0.8))]
roll = raw.groupby(["minute", "city"]).agg(s=("amount", "sum"), c=("amount", "count"), a=("amount", "mean")).reset_index()
true_avg = raw.groupby("city")["amount"].mean()
from_sums = roll.groupby("city").apply(lambda g: g["s"].sum() / g["c"].sum(), include_groups=False)
avg_of_avgs = roll.groupby("city")["a"].mean()
print(f"  Pune true avg {true_avg['Pune']:.2f}; from sum/count {from_sums['Pune']:.2f}; avg of minute avgs {avg_of_avgs['Pune']:.2f}")
assert np.allclose(true_avg, from_sums) and not np.allclose(true_avg, avg_of_avgs, rtol=1e-3)

# 10 -----------------------------------------------------------------------------------------------
ex(10, "the engineer cost at which BUILD beats managed SaaS at 50M rows/month")
sys.path.insert(0, str(ROOT / "labs"))
import io
from contextlib import redirect_stdout
with redirect_stdout(io.StringIO()):
    import lab_07_build_vs_buy_tco as tco
lo, hi = 1_000, 1_000_000
while hi - lo > 100:
    mid = (lo + hi) // 2
    tco.A["fte_year"] = mid
    t = tco.tco_3yr(50)
    lo, hi = (mid, hi) if t["build"] < t["saas"] else (lo, mid)
print(f"  build beats SaaS at 50M rows/month when a loaded engineer-year costs under about {lo:,} USD (illustrative prices)")
assert 50_000 < lo < 80_000

# 13 -----------------------------------------------------------------------------------------------
ex(13, "add gmv and refund_rate to the semantic layer")
spec = semantic.load()
spec = copy.deepcopy(spec)
spec["measures"]["placed_amount"] = {"sql": "SUM(o.amount) FILTER (WHERE o.type = 'placed')"}
spec["metrics"]["gmv"] = {"owner": "marketing", "description": "Value of every order placed.", "expr": "placed_amount"}
spec["metrics"]["refund_rate"] = {"owner": "finance", "description": "refunds / delivered_amount",
                                  "expr": "refunds / NULLIF(delivered_amount, 0)"}
evs = order_events(8_000, seed=91, days=1)
con = duckdb.connect()
con.register("ev", pd.DataFrame(evs))
con.execute("CREATE TABLE order_events AS SELECT * FROM ev")
con.register("rs", pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]))
con.execute("CREATE TABLE restaurants AS SELECT * FROM rs")
sql = semantic.compile_query(["gmv", "net_revenue", "refund_rate"], [], spec=spec, round_to=None)
gmv, net, rr = con.execute(sql).fetchone()
ok = [e for e in evs if e["restaurant_id"] not in TEST_RESTAURANTS]
exp_gmv = sum(e["amount"] for e in ok if e["type"] == "placed")
exp_rr = sum(e["amount"] for e in ok if e["type"] == "refunded") / sum(e["amount"] for e in ok if e["type"] == "delivered")
print(f"  gmv {gmv:,.2f}  net {net:,.2f}  refund rate {rr:.3%}")
assert abs(gmv - exp_gmv) < 0.01 and abs(rr - exp_rr) < 1e-9, (gmv, exp_gmv, rr, exp_rr)

# 14 -----------------------------------------------------------------------------------------------
ex(14, "classify six contract changes")
v1 = ct.load(ROOT / "contracts" / "orders_v1.yaml")
cases = {
    "a: add optional column 'coupon_code'": (lambda c: c["schema"].append({"name": "coupon_code", "type": "string"}), False),
    "b: drop column 'city'": (lambda c: c["schema"].__delitem__(4), True),
    "c: amount float -> string": (lambda c: c["schema"][5].update(type="string"), True),
    "d: order_id int -> bigint": (lambda c: c["schema"][1].update(type="bigint"), False),
    "e: stop sending 'cancelled'": (lambda c: c["schema"][2].update(enum=["placed", "delivered", "refunded"]), False),
    "f: raise amount max to 100000": (lambda c: c["schema"][5].update(max=100000), True),
}
for name, (change, expect_breaking) in cases.items():
    c = copy.deepcopy(v1)
    change(c)
    breaking = any(b for _, b in ct.diff(v1, c))
    print(f"  {name:<34} {'BREAKING' if breaking else 'compatible'}")
    assert breaking == expect_breaking, name

print("\nall checked solutions passed")
