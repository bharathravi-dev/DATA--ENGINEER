"""Lab 04: models, sources and ref(): the DAG dbt builds from ref()/source(), selectors, and compiled SQL."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DBT_DIR, dbt, reset  # noqa: E402

reset()
print("== dbt parses the project: every ref() and source() becomes an edge in the DAG ==")
out, _ = dbt("ls", "--resource-type", "model", "--resource-type", "source", "--resource-type", "seed", "--resource-type", "snapshot", "--output", "name")
print("    " + ", ".join(l.strip() for l in out if l.strip() and " " not in l.strip()))

print("\n== graph selectors ==")
for sel in ["+mart_city_daily_revenue", "stg_orders+", "source:foodrun_app.restaurants+", "tag:none_here"]:
    out, _ = dbt("ls", "--select", sel, "--resource-type", "model", "--resource-type", "snapshot", "--output", "name", check=False)
    names = [l.strip() for l in out if l.strip() and " " not in l.strip()]
    print(f"    --select {sel:34s} -> {names if names else 'nothing selected'}")

print("\n== dbt run --select +fct_orders (builds fct_orders and everything upstream) ==")
dbt("seed")
dbt("snapshot")
dbt("run", "--select", "+fct_orders", show=["OK created", "Done."])

print("\n== compiled SQL: stg_orders (macro expanded, source() resolved) ==")
txt = (DBT_DIR / "target/compiled/foodrun/models/staging/stg_orders.sql").read_text()
print("\n".join("    " + l for l in txt.strip().splitlines() if "from" in l.lower() or "amount" in l.lower()))
print("\n== compiled SQL: fct_orders (the ephemeral int_orders_enriched is inlined as a CTE) ==")
txt = (DBT_DIR / "target/compiled/foodrun/models/marts/fct_orders.sql").read_text()
print("\n".join("    " + l for l in txt.strip().splitlines()[:6]))
print("    ...")
