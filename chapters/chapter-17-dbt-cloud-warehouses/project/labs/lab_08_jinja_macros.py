"""Lab 08: Jinja and macros: a macro used in a model, a loop that generates columns, vars, and run-operation."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DBT_DIR, dbt, q, reset  # noqa: E402

reset()
dbt("build")
print("== mart_city_daily_revenue.sql: the {% for m in methods %} loop, compiled ==")
txt = (DBT_DIR / "target/compiled/foodrun/models/marts/mart_city_daily_revenue.sql").read_text()
for l in txt.splitlines():
    if "revenue_" in l or "as revenue" in l:
        print("    " + l.strip())
print("\n    sample row:", q("select order_date, city, revenue, revenue_upi, revenue_card, revenue_cash, revenue_wallet from marts.mart_city_daily_revenue order by 1, 2 limit 1")[0])

print("\n== var(): change the revenue rule without editing SQL ==")
base = q("select round(sum(revenue), 2), sum(delivered_orders) from marts.mart_city_daily_revenue")[0]
dbt("run", "--select", "fct_orders", "mart_city_daily_revenue", "--full-refresh", "--vars", "{min_order_rupees: 500}")
high = q("select round(sum(revenue), 2), sum(delivered_orders) from marts.mart_city_daily_revenue")[0]
print(f"    min_order_rupees=0   -> revenue {base[0]:,.2f} from {base[1]} orders")
print(f"    min_order_rupees=500 -> revenue {high[0]:,.2f} from {high[1]} orders")

print("\n== run-operation: call a macro directly (here: print GRANT statements for every mart table) ==")
dbt("run-operation", "grant_select", "--args", "{role: analyst}", show=["grant select"])

print("\n== built-in context: target, this, env_var, is_incremental() ==")
dbt("compile", "--inline", "select '{{ target.name }}' as target, '{{ target.type }}' as adapter, {{ cents_to_rupees('12345') }} as rupees",
    show=["select '"])
