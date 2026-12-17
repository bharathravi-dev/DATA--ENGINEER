"""Lab 02 (lesson 02): medallion at company scale = layers with owners, SLAs and a reconciliation contract.

1. Build Bronze -> Silver -> Gold for FoodRun orders in DuckDB.
2. Reconcile row counts between layers with a reason for every dropped row.
3. A layer registry (owner, freshness SLA, consumers) plus last night's run log produces an SLA
   report: which layers breached, what is at risk downstream, and who to tell.
"""
import sys
import random
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import pandas as pd
from common import TEST_RESTAURANTS, order_events, title

title("1. Build the layers")
events = order_events(20_000, seed=21, days=1)
rnd = random.Random(5)
raw = []
for e in events:
    raw.append(dict(e, source_file=f"orders_{e['ingest_time']:%H}.json"))
    if rnd.random() < 0.03:                             # producer retries -> exact duplicates
        raw.append(dict(e, source_file=f"orders_{e['ingest_time']:%H}.json"))
for r in rnd.sample(raw, 40):                           # a buggy app version sent negative amounts
    r["amount"] = -abs(r["amount"])
for r in rnd.sample(raw, 25):
    r["city"] = None                                    # and some with no city

con = duckdb.connect()
con.register("raw", pd.DataFrame(raw))
test_ids = ",".join(map(str, TEST_RESTAURANTS))
con.execute("CREATE TABLE bronze AS SELECT *, now() AS _loaded_at FROM raw")            # as-is, append-only
con.execute("""CREATE TABLE silver_rejects AS
    SELECT *, CASE WHEN amount < 0 THEN 'negative_amount' ELSE 'missing_city' END AS reason
    FROM (SELECT DISTINCT * EXCLUDE (_loaded_at, source_file) FROM bronze)
    WHERE amount < 0 OR city IS NULL""")
con.execute("""CREATE TABLE silver AS
    SELECT DISTINCT * EXCLUDE (_loaded_at, source_file) FROM bronze
    WHERE amount >= 0 AND city IS NOT NULL""")
con.execute(f"""CREATE TABLE gold_city_daily AS
    SELECT CAST(event_time AS DATE) AS day, city,
           COUNT(*) FILTER (WHERE type = 'delivered') AS delivered_orders,
           ROUND(SUM(CASE type WHEN 'delivered' THEN amount WHEN 'refunded' THEN -amount ELSE 0 END), 2)
               AS net_revenue
    FROM silver WHERE restaurant_id NOT IN ({test_ids}) GROUP BY ALL ORDER BY day, city""")
for t in ["bronze", "silver", "silver_rejects", "gold_city_daily"]:
    print(f"  {t:<16} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>8,} rows")

title("2. Reconciliation contract: every Bronze row is accounted for")
bronze = con.execute("SELECT COUNT(*) FROM bronze").fetchone()[0]
distinct = con.execute("SELECT COUNT(*) FROM (SELECT DISTINCT * EXCLUDE (_loaded_at, source_file) FROM bronze)").fetchone()[0]
silver = con.execute("SELECT COUNT(*) FROM silver").fetchone()[0]
rejects = dict(con.execute("SELECT reason, COUNT(*) FROM silver_rejects GROUP BY reason").fetchall())
print(f"  bronze rows                 {bronze:>8,}")
print(f"  - exact duplicates removed  {bronze - distinct:>8,}")
for reason, n in sorted(rejects.items()):
    print(f"  - rejected: {reason:<16}{n:>8,}")
print(f"  = silver rows               {silver:>8,}")
assert bronze - (bronze - distinct) - sum(rejects.values()) == silver
print("  balanced: Bronze = duplicates + rejects + Silver. Unexplained loss would fail the run.")

title("3. Layer registry + run log -> SLA report")
REGISTRY = {
    "bronze.orders":          dict(owner="ingestion-platform", sla_minutes_after_close=30, upstream=[],
                                   consumers=["silver.orders"]),
    "silver.orders":          dict(owner="orders-domain", sla_minutes_after_close=90, upstream=["bronze.orders"],
                                   consumers=["gold.city_daily", "gold.restaurant_payouts"]),
    "gold.city_daily":        dict(owner="analytics-eng", sla_minutes_after_close=180, upstream=["silver.orders"],
                                   consumers=["CEO dashboard", "city ops weekly"]),
    "gold.restaurant_payouts": dict(owner="finance-data", sla_minutes_after_close=240, upstream=["silver.orders"],
                                    consumers=["payouts job (money!)"]),
}
DAY_CLOSE = datetime(2026, 3, 2, 0, 0)
RUN_LOG = {   # when each table finished last night; silver hit a skewed partition and ran late
    "bronze.orders": DAY_CLOSE + timedelta(minutes=22),
    "silver.orders": DAY_CLOSE + timedelta(minutes=141),
    "gold.city_daily": None,                # still waiting on silver
    "gold.restaurant_payouts": None,
}
NOW = DAY_CLOSE + timedelta(minutes=200)

print(f"  now = {NOW:%H:%M}, day closed at {DAY_CLOSE:%H:%M}")
print(f"  {'table':<24} {'owner':<20} {'due':>6} {'done':>6}  status")
breached = []
for name, meta in REGISTRY.items():
    due = DAY_CLOSE + timedelta(minutes=meta["sla_minutes_after_close"])
    done = RUN_LOG[name]
    if done is None:
        status = "BREACHED (not done)" if NOW > due else "at risk: upstream late" \
            if any(n in breached for n in meta["upstream"]) else "running"
    else:
        status = "ok" if done <= due else f"BREACHED by {int((done - due).total_seconds() // 60)} min"
    if status.startswith("BREACHED"):
        breached.append(name)
    print(f"  {name:<24} {meta['owner']:<20} {due:%H:%M} {done.strftime('%H:%M') if done else '--':>6}  {status}")


def downstream(name, seen=None):
    seen = seen or []
    for c in REGISTRY.get(name, {}).get("consumers", []):
        if c not in seen:
            seen.append(c)
            downstream(c, seen)
    return seen


print("\n  Who to notify:")
for b in breached:
    print(f"   {b} (owner {REGISTRY[b]['owner']}) -> impacts {downstream(b)}")
print("  The owner of the FIRST breach (silver) gets paged; gold owners get a heads-up, not a page.")
