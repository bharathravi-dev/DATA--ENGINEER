"""Lab 05 (lesson 05): a metadata, catalog and lineage STRATEGY, measured.

Ch 20 built a catalog and OpenLineage events. Here we run the platform view over 40 tables:
1. Lineage collected automatically from job run events (OpenLineage-shaped JSON), not drawn by hand.
2. Catalog health KPIs: owner, description, classification, lineage, certification coverage.
3. Blast radius of a change, ranked by downstream criticality.
4. Stale tables (no reads in 90 days) -> deprecation candidates, with their storage cost.
"""
import json
import random
import sys
from collections import defaultdict, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title

rnd = random.Random(27)
DOMAINS = ["orders", "riders", "payments", "restaurants", "marketing"]
tables = {}
for d in DOMAINS:
    tables[f"bronze.{d}_raw"] = dict(layer="bronze", domain=d)
    tables[f"silver.{d}"] = dict(layer="silver", domain=d)
    for g in range(rnd.randint(2, 4)):
        tables[f"gold.{d}_{['daily', 'weekly', 'by_city', 'kpis'][g]}"] = dict(layer="gold", domain=d)
tables["gold.ceo_dashboard"] = dict(layer="gold", domain="analytics", critical=True)
tables["gold.restaurant_payouts"] = dict(layer="gold", domain="payments", critical=True)
tables["gold.ml_eta_features"] = dict(layer="gold", domain="riders", critical=True)
for name, t in tables.items():   # metadata completeness varies, as in every real catalog
    t["owner"] = f"{t['domain']}-team" if rnd.random() < 0.8 else None
    t["description"] = "..." if rnd.random() < 0.6 else None
    t["classification"] = rnd.choice(["internal", "confidential"]) if rnd.random() < 0.7 else None
    t["certified"] = t["layer"] == "gold" and rnd.random() < 0.4
    t["last_read_days"] = rnd.choice([0, 1, 2, 5, 12, 30, 95, 140, 400])
    t["size_gb"] = round(rnd.uniform(1, 800), 1)

title("1. Lineage from run events")
events = []
for d in DOMAINS:
    events.append({"eventType": "COMPLETE", "job": {"name": f"{d}_silver"}, "inputs": [{"name": f"bronze.{d}_raw"}],
                   "outputs": [{"name": f"silver.{d}"}]})
    for g in [n for n in tables if n.startswith(f"gold.{d}_")]:
        events.append({"eventType": "COMPLETE", "job": {"name": g.replace(".", "_")}, "inputs": [{"name": f"silver.{d}"}],
                       "outputs": [{"name": g}]})
events += [
    {"eventType": "COMPLETE", "job": {"name": "ceo"}, "inputs": [{"name": "gold.orders_daily"}, {"name": "gold.payments_daily"}],
     "outputs": [{"name": "gold.ceo_dashboard"}]},
    {"eventType": "COMPLETE", "job": {"name": "payouts"}, "inputs": [{"name": "silver.orders"}, {"name": "silver.payments"}],
     "outputs": [{"name": "gold.restaurant_payouts"}]},
    {"eventType": "COMPLETE", "job": {"name": "eta"}, "inputs": [{"name": "silver.riders"}, {"name": "silver.orders"}],
     "outputs": [{"name": "gold.ml_eta_features"}]},
]
down = defaultdict(set)
for e in events:
    for i in e["inputs"]:
        for o in e["outputs"]:
            down[i["name"]].add(o["name"])
with_lineage = {n for n in tables if n in down or any(n in v for v in down.values())}
print(f"  {len(events)} run events -> {sum(len(v) for v in down.values())} edges; sample event:")
print(f"  {json.dumps(events[0])}")

title("2. Catalog health KPIs (what the platform team reports monthly)")
n = len(tables)
kpis = {
    "owner set": sum(bool(t["owner"]) for t in tables.values()),
    "description": sum(bool(t["description"]) for t in tables.values()),
    "classification": sum(bool(t["classification"]) for t in tables.values()),
    "lineage captured": len(with_lineage),
    "gold certified": sum(t["certified"] for t in tables.values()),
}
gold_n = sum(t["layer"] == "gold" for t in tables.values())
for k, v in kpis.items():
    denom = gold_n if k == "gold certified" else n
    bar = "#" * int(v / denom * 20)
    print(f"  {k:<18} {v:>3}/{denom:<3} {v / denom:>5.0%}  {bar}")
print("  Targets go in the platform OKRs (e.g. 100% owner, 95% classification). Lineage is 100% because it is")
print("  emitted by the jobs; the rest depends on people, so the golden path makes those fields mandatory.")

title("3. Blast radius: a breaking change to silver.orders")


def downstream(node):
    seen, q = [], deque([node])
    while q:
        for nxt in sorted(down[q.popleft()]):
            if nxt not in seen:
                seen.append(nxt)
                q.append(nxt)
    return seen


impacted = downstream("silver.orders")
crit = [t for t in impacted if tables[t].get("critical")]
print(f"  {len(impacted)} downstream tables; critical: {crit}")
owners = sorted({tables[t]['owner'] or 'UNOWNED' for t in impacted})
print(f"  owners to notify: {owners}")
if "UNOWNED" in owners:
    print("  An unowned downstream table means nobody can approve the change: fix ownership first.")

title("4. Stale tables -> deprecation candidates")
stale = sorted([(n, t) for n, t in tables.items() if t["last_read_days"] > 90 and not t.get("critical")],
               key=lambda x: -x[1]["size_gb"])
for nme, t in stale[:6]:
    feeds = downstream(nme)
    print(f"  {nme:<26} no human/BI read for {t['last_read_days']:>3} days, {t['size_gb']:>6,.1f} GB, "
          f"feeds {len(feeds)} table(s)")
print(f"  {len(stale)} candidates, {sum(t['size_gb'] for _, t in stale):,.0f} GB. Process: mark deprecated in the catalog ->")
print("  notify owners and downstream -> revoke reads for 30 days (scream test) -> archive -> delete.")
print("  silver.orders looks stale to people but feeds 7 tables: job reads count. Check lineage before deleting.")
