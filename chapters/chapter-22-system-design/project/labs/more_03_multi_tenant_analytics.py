"""More designs 03: multi-tenant SaaS analytics. FoodRun sells dashboards to 50 restaurant chains.
Tenant isolation, noisy neighbours and partition layout (DuckDB + sqlglot)."""
import numpy as np
import pandas as pd
import duckdb
import sqlglot
from sqlglot import exp

rng = np.random.default_rng(22)
tenants = np.arange(1, 51)
weights = 1 / tenants ** 1.1                                    # Zipf-like: a few huge chains, many small ones
weights /= weights.sum()
n = 500_000
df = pd.DataFrame({"tenant_id": rng.choice(tenants, n, p=weights), "day": rng.integers(1, 31, n),
                   "amount": rng.uniform(150, 1200, n).round(2)})
con = duckdb.connect()
con.register("orders", df)

print("== Tenant sizes ==")
top = con.execute("SELECT tenant_id, count(*) n FROM orders GROUP BY 1 ORDER BY n DESC").fetchall()
print(f"largest tenant: {top[0][1]:,} rows ({top[0][1] / n:.0%}); smallest: {top[-1][1]:,} rows")
print(f"top 5 tenants hold {sum(r[1] for r in top[:5]) / n:.0%} of rows")


def tenant_sql(sql: str, tenant_id: int) -> str:
    """Every query from the app goes through here: inject the tenant filter, refuse anything else."""
    tree = sqlglot.parse_one(sql, read="duckdb")
    if not isinstance(tree, exp.Select):
        raise PermissionError("read-only")
    tables = {t.name for t in tree.find_all(exp.Table)}
    if tables - {"orders"}:
        raise PermissionError(f"tables not allowed: {tables - {'orders'}}")
    for t in list(tree.find_all(exp.Table)):                     # replace the table with a tenant-scoped subquery
        t.replace(sqlglot.parse_one(f"(SELECT * FROM orders WHERE tenant_id = {int(tenant_id)}) AS {t.alias_or_name}"))
    return tree.sql(dialect="duckdb")


print("\n== Isolation ==")
q = "SELECT count(*), round(sum(amount), 2) FROM orders"
mine = con.execute(tenant_sql(q, 7)).fetchone()
truth = con.execute("SELECT count(*), round(sum(amount), 2) FROM orders WHERE tenant_id = 7").fetchone()
print(f"tenant 7 sees {mine}; matches its own rows only: {mine == truth}")
sneaky = "SELECT tenant_id, count(*) FROM orders WHERE tenant_id = 1 OR 1=1 GROUP BY 1"
rows = con.execute(tenant_sql(sneaky, 7)).fetchall()
print(f"injection attempt ({sneaky[:45]}...) returns tenants: {sorted({r[0] for r in rows})}")
for bad in ["DELETE FROM orders", "SELECT * FROM pg_catalog.pg_tables"]:
    try:
        tenant_sql(bad, 7)
    except PermissionError as e:
        print(f"blocked: {bad[:30]:30s} -> {e}")

print("\n== Noisy neighbour: rows scanned per dashboard refresh ==")
for t in (1, 25, 50):
    scanned = con.execute(f"SELECT count(*) FROM orders WHERE tenant_id = {t}").fetchone()[0]
    print(f"tenant {t:2d}: {scanned:7,} rows  (quota idea: credits/day proportional to plan, queue big queries)")

print("\n== Layout: files if partitioned by tenant and day ==")
files = con.execute("SELECT count(*) FROM (SELECT DISTINCT tenant_id, day FROM orders)").fetchone()[0]
small = con.execute("SELECT count(*) FROM (SELECT tenant_id, day, count(*) c FROM orders GROUP BY ALL) WHERE c < 1000").fetchone()[0]
print(f"partition files: {files:,}; with < 1,000 rows: {small:,} -> small-file problem")
print("Better: partition by day, cluster/sort by tenant_id (Z-order / liquid clustering); "
      "dedicated tables only for the few largest tenants or regulated ones.")
