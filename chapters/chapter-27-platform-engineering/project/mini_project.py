"""Chapter 27 mini project: the FoodRun data platform blueprint, run end to end.

Three domain teams onboard through the golden path on the same day:
  orders       SQLite orders database, incremental on updated_at, phone column is PII
  riders       JSONL shift export from the rider app, phone column is PII
  restaurants  CSV directory export
For each product the platform:
  1. scaffolds it (platform_kit.cli new)
  2. runs it (ingest -> Bronze, transform -> Silver, data checks)
  3. runs the automated production-readiness review (11 items)
  4. checks the infrastructure plan with the policy gate (policies/policies.py, same rules as the Rego)
  5. registers it in the catalog with lineage and owner
and writes results/platform_report.md: one table a platform lead can take to a steering meeting.

python mini_project.py            # report; exit 0
python mini_project.py --strict   # exit 1 if any product is not production-ready (what CI would do)
"""
import json
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "policies"))
import pandas as pd
import policies
from common import WORK, order_events, restaurants, title
from platform_kit import cli, engine

base = WORK / "mini"
shutil.rmtree(base, ignore_errors=True)
src = base / "sources"
src.mkdir(parents=True)
lake, products = base / "lake", base / "products"

# ---- source systems -----------------------------------------------------------------------------------------
ev = [e for e in order_events(2_000, seed=2727, days=1) if e["type"] == "placed"]
with sqlite3.connect(src / "orders.db") as c:
    c.execute("CREATE TABLE orders (order_id INT, restaurant_id INT, city TEXT, amount REAL, customer_phone TEXT, updated_at INT)")
    c.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)",
                  [(e["order_id"], e["restaurant_id"], e["city"], e["amount"], f"+91-97{e['order_id']:08d}", i)
                   for i, e in enumerate(ev)])
riders = [dict(shift_id=50_000 + i, rider_id=1000 + i % 300, shift_date=f"2026-03-0{1 + i // 300}", city=e["city"],
               hours=round(4 + (i % 7) * 0.75, 2), rider_phone=f"+91-96{i % 300:08d}") for i, e in enumerate(ev[:900])]
(src / "rider_shifts.jsonl").write_text("\n".join(json.dumps(r) for r in riders))
pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]).to_csv(src / "restaurants.csv", index=False)

SPECS = [
    dict(domain="orders", name="placed-orders", source="sqlite", owner="orders-domain-team", classification="confidential",
         key="order_id", path=src / "orders.db", table="orders", watermark="updated_at",
         columns=[("order_id", "bigint", False), ("restaurant_id", "bigint", False), ("city", "string", False),
                  ("amount", "double", False), ("customer_phone", "string", True)],
         description="One row per placed order, latest version; phone masked for non-support roles.", release=True),
    dict(domain="riders", name="shifts", source="jsonl", owner="riders-team", classification="confidential",
         key="shift_id", path=src / "rider_shifts.jsonl", table=None, watermark=None,
         columns=[("shift_id", "bigint", False), ("rider_id", "bigint", False), ("shift_date", "string", False), ("city", "string", False),
                  ("hours", "double", False), ("rider_phone", "string", True)],
         description=None, release=False),        # the team hasn't finished: shows what the review catches
    dict(domain="restaurants", name="directory", source="csv", owner="restaurant-platform-data", classification="internal",
         key="restaurant_id", path=src / "restaurants.csv", table=None, watermark=None,
         columns=[("restaurant_id", "bigint", False), ("name", "string", False), ("city", "string", False),
                  ("cuisine", "string", False)],
         description="Every live restaurant with its city and cuisine. Refreshed hourly from the partner portal.",
         release=True),
]

title("1. Onboard three teams through the golden path")
rows, catalog = [], []
for s in SPECS:
    p = cli.new(s["domain"], s["name"], s["source"], s["owner"], s["classification"], products, s["columns"], s["key"],
                str(s["path"].resolve()), s["table"], s["watermark"], repo_root=ROOT)
    desc = p / "product.yaml"
    text = desc.read_text()
    if s["description"]:
        text = text.replace("TODO one sentence a consumer understands.", s["description"])
    if s["release"]:
        text = text.replace("version: 0.1.0", "version: 1.0.0")
    desc.write_text(text)
    print(f"  scaffolded {p.relative_to(base)}")

title("2-3. Run each product and review it for production")
for s in SPECS:
    p = products / f"{s['domain']}.{s['name']}"
    run = engine.run(p, lake)
    items = cli.ready(p, lake)
    failed = [n for n, ok in items if not ok]
    rows.append(dict(product=f"{s['domain']}.{s['name']}", owner=s["owner"], silver_rows=run["silver_rows"],
                     checks="pass" if not run["failures"] else "; ".join(run["failures"]),
                     ready=f"{len(items) - len(failed)}/{len(items)}", missing=failed))
    print(f"  {rows[-1]['product']:<22} rows={run['silver_rows']:>5}  data checks={rows[-1]['checks']:<5}  "
          f"ready {rows[-1]['ready']}" + (f"  missing: {', '.join(failed)}" if failed else ""))

title("4. Infrastructure policy gate")
plan = json.loads((ROOT / "infra/products/plan.json").read_text())
violations = policies.deny(plan)
by_module = {}
for v in violations:
    by_module.setdefault(v.split(".aws_")[0], []).append(v.split(": ", 1)[1])
modules = sorted({rc.get("module_address") for rc in plan["resource_changes"]})
for m in modules:
    print(f"  {m:<28} {'PASS' if m not in by_module else 'DENY ' + str(len(by_module[m])) + ' violations'}")

title("5. Catalog registration with lineage")
for s in SPECS:
    d = engine.load_yaml(products / f"{s['domain']}.{s['name']}" / "product.yaml")
    catalog.append(dict(name=f"silver.{d['domain']}_{d['name']}", owner=d["owner"], classification=d["classification"],
                        pii=[c["name"] for c in d["output_port"]["columns"] if c.get("pii")],
                        lineage=f"{s['source']}:{s['path'].name} -> bronze.{d['domain']}_{d['name']}_raw -> "
                                f"silver.{d['domain']}_{d['name']}",
                        version=d["version"], description=d["description"]))
for c in catalog:
    print(f"  {c['name']:<32} owner={c['owner']:<25} pii={','.join(c['pii']) or '-':<15} v{c['version']}")
(base / "catalog.json").write_text(json.dumps(catalog, indent=2))

# ---- the report --------------------------------------------------------------------------------------------
ready_n = sum(not r["missing"] for r in rows)
lines = ["# FoodRun data platform: onboarding report", "",
         "Generated by `mini_project.py` (Chapter 27). All numbers come from the run, nothing is typed in.", "",
         f"**{ready_n} of {len(rows)} products are production-ready.** "
         f"Infrastructure policy gate: {len(modules) - len(by_module)} of {len(modules)} modules pass.", "",
         "## Data products", "",
         "| product | owner | Silver rows | data checks | readiness | still missing |",
         "|---|---|---:|---|---|---|"]
for r in rows:
    lines.append(f"| {r['product']} | {r['owner']} | {r['silver_rows']:,} | {r['checks']} | {r['ready']} | "
                 f"{', '.join(r['missing']) or '-'} |")
lines += ["", "## Infrastructure policy gate", "", "| module | result |", "|---|---|"]
for m in modules:
    lines.append(f"| {m} | {'pass' if m not in by_module else '<br>'.join(by_module[m])} |")
lines += ["", "## Catalog", "", "| table | owner | classification | PII columns | lineage |", "|---|---|---|---|---|"]
for c in catalog:
    lines.append(f"| {c['name']} | {c['owner']} | {c['classification']} | {', '.join(c['pii']) or '-'} | {c['lineage']} |")
lines += ["", "## What the platform team does next", "",
          "- riders.shifts: the team writes its description and releases 1.0.0; nothing else is needed.",
          "- marketing_exports infra: blocked until owner tag, public access block and KMS are fixed (or a waiver"
          " with an owner and an expiry is approved, see lesson 08).",
          "- Platform KPI to track: time from `new` to production-ready, per team, per month."]
(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results/platform_report.md").write_text("\n".join(lines) + "\n")
print(f"\n  wrote results/platform_report.md ({ready_n}/{len(rows)} products ready)")

assert ready_n == 2 and rows[1]["missing"] == ["description written (no TODO)", "version >= 1.0.0 for prod"]
if "--strict" in sys.argv and ready_n < len(rows):
    sys.exit(1)
