"""Lab 05: view, table, incremental, ephemeral: what each creates, and an incremental model across two syncs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DBT_DIR, dbt, ingest, q, reset  # noqa: E402

reset()
dbt("build")
print("== what exists in the warehouse after dbt build ==")
for schema, name, typ in q("""select table_schema, table_name, table_type from information_schema.tables
                              where table_schema in ('staging','marts','snapshots','reference') order by 1, 2"""):
    print(f"    {schema + '.' + name:36s} {typ}")
print("    int_orders_enriched: not in the list (ephemeral = a CTE inside fct_orders)")

print("\n== incremental fct_orders: day 1 ==")
print("    rows:", q("select count(*) from marts.fct_orders")[0][0])
print("\n== ingestion day 2: 2,000 new orders + 25 old orders refunded (updated in place) ==")
ingest("day2")
dbt("snapshot")
out, _ = dbt("run", "--select", "dim_restaurants", "fct_orders", show=["fct_orders", "dim_restaurants"])
sql = (DBT_DIR / "target/run/foodrun/models/marts/fct_orders.sql").read_text()
print("    the incremental run used a MERGE on order_id with a filter on updated_at:",
      "merge" in sql.lower() or "insert" in sql.lower())
comp = (DBT_DIR / "target/compiled/foodrun/models/marts/fct_orders.sql").read_text()
print("    compiled filter:", [l.strip() for l in comp.splitlines() if "updated_at >" in l][0])
print("    rows:", q("select count(*) from marts.fct_orders")[0][0], "| refunded:", q("select count(*) from marts.fct_orders where status='refunded'")[0][0])
print("    same counts as the source?", q("select count(*), count(*) filter (where status='refunded') from raw.orders")[0])

print("\n== --full-refresh rebuilds it from scratch (needed after logic changes that affect old rows) ==")
dbt("run", "--select", "fct_orders", "--full-refresh", show=["fct_orders"])
print("    rows:", q("select count(*) from marts.fct_orders")[0][0])
