"""Lab 03 (lesson 03): data mesh in miniature.

Four domains publish data products as YAML descriptors. The self-serve platform:
  1. checks every descriptor against the federated governance policies (mesh_policy.py),
  2. builds a catalog so consumers can discover products without asking around,
  3. draws cross-domain lineage and finds a dependency cycle,
  4. shows the payments team fixing their product until it passes.
"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
import mesh_policy as mp

title("1. Governance check of every published product")
errors, per = mp.report(ROOT / "products")
print(f"\n  {errors} errors: the platform blocks publishing until they're fixed.")

products = mp.load(ROOT / "products")
title("2. Catalog: what a consumer searching for 'order' sees")
for key, d in products.items():
    text = (d["name"] + " " + d["description"]).lower()
    if "order" in text:
        cols = ", ".join(c["name"] for c in d["output_port"]["columns"])
        print(f"  {key} v{d['version']}  owner={d['owner'] or '?'}  freshness SLO="
              f"{d['slo'].get('freshness_minutes', '?')} min\n    {d['description']}\n    columns: {cols}")

title("3. Cross-domain lineage")
for key, d in products.items():
    for i in d.get("inputs") or []:
        print(f"  {i:<28} -> {key}")
print("  payments.settlements reads marketing.campaign_costs, which reads payments.settlements:")
print("  a cycle. Neither can be rebuilt from scratch, and a bad change loops forever.")

title("4. Payments fixes its product")
fixed = copy.deepcopy(products)
s = fixed["payments.settlements"]
s.update(owner="payments-data", version="1.2.0")
s["output_port"].update(format="delta", location="catalog.payments.settlements")
for c in s["output_port"]["columns"]:
    if c["pii"]:
        c["masking"] = "tokenize"
s["slo"]["freshness_minutes"] = 360
s["inputs"] = ["orders.delivered_orders"]          # campaign costs now joined downstream, in marketing
remaining = mp.check_product(s) + [(sev, m) for sev, k, m in mp.check_graph(fixed) if k == "payments.settlements"]
print(f"  settlements issues after fix: {remaining or 'none'}")
others = [(k, m) for sev, k, m in mp.check_graph(fixed) if sev == "ERROR"]
print(f"  graph errors left in the mesh: {others or 'none'}")
assert not remaining and not others
print("  The platform team wrote the rules once; each domain fixed its own product.")
