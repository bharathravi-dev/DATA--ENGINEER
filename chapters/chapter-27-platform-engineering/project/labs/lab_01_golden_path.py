"""Lab 01 (lesson 01): a golden path and self-serve ingestion.

1. Two source systems: an orders database (SQLite) and a restaurants CSV export.
2. Two teams scaffold data products with ONE command each (`platform_kit.cli new`).
3. The platform engine ingests (incrementally for the database), transforms with the team's SQL, checks.
4. The automated production-readiness review: what the golden path gives for free, and what the team still owes.
5. What the teams wrote vs what the platform wrote.
"""
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
from common import WORK, order_events, restaurants, title
from platform_kit import cli, engine

base = WORK / "lab01"
shutil.rmtree(base, ignore_errors=True)
(base / "sources").mkdir(parents=True)
lake, products = base / "lake", base / "products"

title("1. Source systems")
ev = [e for e in order_events(3_000, seed=27, days=1) if e["type"] == "placed"]
db = base / "sources" / "orders.db"
with sqlite3.connect(db) as c:
    c.execute("CREATE TABLE orders (order_id INT, restaurant_id INT, city TEXT, amount REAL, customer_phone TEXT, updated_at INT)")
    c.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)",
                  [(e["order_id"], e["restaurant_id"], e["city"], e["amount"], f"+91-98{e['order_id']:08d}", i)
                   for i, e in enumerate(ev[:2000])])
pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]).to_csv(base / "sources" / "restaurants.csv", index=False)
print(f"  orders.db: 2,000 orders; restaurants.csv: {len(restaurants())} rows")

title("2. Scaffold two data products (one command each)")
cmd = [sys.executable, "-m", "platform_kit.cli", "new", "--domain", "orders", "--name", "placed-orders", "--source",
       "sqlite", "--owner", "orders-domain-team", "--classification", "confidential", "--out", str(products),
       "--key", "order_id", "--source-path", str((base / "sources" / "orders.db").resolve()), "--table", "orders",
       "--watermark", "updated_at",
       "--columns", "order_id:bigint,restaurant_id:bigint,city:string,amount:double,customer_phone:string:pii"]
print("  $ python -m platform_kit.cli new --domain orders --name placed-orders --source sqlite ...")
out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
print("   ", Path(out).relative_to(ROOT))
p2 = cli.new("restaurants", "directory", "csv", "restaurant-platform-data", "internal", products,
             [("restaurant_id", "bigint", False), ("name", "string", False), ("city", "string", False),
              ("cuisine", "string", False)], "restaurant_id", str((base / "sources" / "restaurants.csv").resolve()),
             repo_root=ROOT)
print(f"    {p2.relative_to(ROOT)}")
p1 = products / "orders.placed-orders"
for f in sorted(p1.rglob("*")):
    if f.is_file():
        print(f"     {f.relative_to(products)}")

title("3. Run: ingest -> Bronze, transform -> Silver, checks")
r = engine.run(p1, lake)
print(f"  orders run 1: {r}")
with sqlite3.connect(db) as c:                                  # the app writes 500 new orders, updates 20
    c.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)",
                  [(e["order_id"], e["restaurant_id"], e["city"], e["amount"], f"+91-98{e['order_id']:08d}", 2000 + i)
                   for i, e in enumerate(ev[2000:2500])])
    c.execute("UPDATE orders SET amount = amount + 10, updated_at = updated_at + 5000 WHERE order_id IN "
              "(SELECT order_id FROM orders ORDER BY order_id LIMIT 20)")
with sqlite3.connect(db) as c:
    expected = c.execute("SELECT COUNT(*) FROM orders WHERE updated_at > 1999").fetchone()[0]
r = engine.run(p1, lake)
print(f"  orders run 2: {r}")
print(f"  only rows changed since the last watermark were read ({expected}: 500 new + updated old ones);")
print("  Silver keeps the latest version of each order.")
assert r["ingested"] == expected and r["silver_rows"] == 2500 and not r["failures"]
r = engine.run(p2, lake)
print(f"  restaurants:  {r}")

title("4. Production readiness review (automated)")
items = cli.ready(p1, lake)
for name, ok in items:
    print(f"  {'✓' if ok else '✗'} {name}")
desc_path = p1 / "product.yaml"
desc_path.write_text(desc_path.read_text().replace("version: 0.1.0", "version: 1.0.0").replace(
    "TODO one sentence a consumer understands.", "One row per placed order, latest version, phone masked for non-support roles."))
items = cli.ready(p1, lake)
print(f"  after the team writes the description and releases 1.0.0: {sum(ok for _, ok in items)}/{len(items)} pass")
assert all(ok for _, ok in items)

title("5. Who wrote what")
team = sum(len(f.read_text().splitlines()) for f in [p1 / "ingest.yaml", p1 / "transform.sql"])
generated = sum(len(f.read_text().splitlines()) for f in p1.rglob("*")
                if f.is_file() and "cache" not in str(f) and f.suffix != ".pyc")
platform = sum(len(f.read_text().splitlines()) for f in (ROOT / "platform_kit").glob("*.py")) + \
    len((ROOT / "infra/modules/data_product/main.tf").read_text().splitlines())
print(f"  team-specific config + SQL: {team} lines; generated scaffold: {generated} lines; platform code: {platform} lines")
print("  The team reviews ~10 lines that are about THEIR data. Ingestion, idempotency, lineage columns, checks,")
print("  CI, infra and the runbook come from the platform, maintained once for every team.")
