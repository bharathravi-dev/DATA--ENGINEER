"""Code-checked answers for Chapter 34 exercises 1-6. Needs the stack (infra/up.sh).

    python solutions/solutions.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datetime import datetime  # noqa: E402

from common import IST, ist_date, kusto, make_orders, sql_conn  # noqa: E402

RESULTS = []


def show(n, title, ok, body):
    RESULTS.append((n, ok))
    print(f"\n=== Exercise {n}: {title}  [{'OK' if ok else 'MISMATCH'}]")
    print(body)


orders = make_orders()

# 1. T-SQL: top 2 SKUs by units per city with a window function
with sql_conn() as c:
    cur = c.cursor()
    cur.execute("IF DB_ID('foodrun_ex') IS NOT NULL BEGIN ALTER DATABASE foodrun_ex SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                "DROP DATABASE foodrun_ex; END")
    cur.execute("CREATE DATABASE foodrun_ex")
with sql_conn("foodrun_ex") as c:
    cur = c.cursor()
    cur.execute("CREATE TABLE dbo.order_items (order_id BIGINT, city NVARCHAR(30), sku NVARCHAR(40), qty INT, price DECIMAL(10,2), "
                "status NVARCHAR(20), placed_at DATETIME2)")
    cur.executemany("INSERT dbo.order_items VALUES (%d,%s,%s,%d,%s,%s,%s)",
                    [(o["order_id"], o["city"], i["sku"], i["qty"], i["price"], o["status"], o["placed_at"][:19])
                     for o in orders for i in o["items"]])
    cur.execute("""WITH u AS (SELECT city, sku, SUM(qty) AS units FROM dbo.order_items GROUP BY city, sku),
                        r AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY city ORDER BY units DESC, sku) AS rn FROM u)
                   SELECT city, sku, units FROM r WHERE rn <= 2 ORDER BY city, rn""")
    top = cur.fetchall()
    units = defaultdict(Counter)
    for o in orders:
        for i in o["items"]:
            units[o["city"]][i["sku"]] += i["qty"]
    exp = [(c, s, u) for c in sorted(units) for s, u in sorted(units[c].items(), key=lambda kv: (-kv[1], kv[0]))[:2]]
    show(1, "T-SQL: top 2 SKUs per city (ROW_NUMBER)", [tuple(r) for r in top] == exp,
         "\n".join(f"{c:10s} {s:18s} {u}" for c, s, u in top))

    # 2. T-SQL: 7-day share of revenue by city, IST dates (AT TIME ZONE)
    cur.execute("""SELECT city, CAST(SUM(qty * price) AS FLOAT) AS revenue,
                          CAST(100.0 * SUM(qty * price) / SUM(SUM(qty * price)) OVER () AS DECIMAL(5,1)) AS share
                   FROM dbo.order_items
                   WHERE status = 'delivered'
                     AND CAST(placed_at AT TIME ZONE 'UTC' AT TIME ZONE 'India Standard Time' AS DATE)
                         BETWEEN '2026-12-01' AND '2026-12-07'
                   GROUP BY city ORDER BY revenue DESC""")
    share = cur.fetchall()
    py = defaultdict(float)
    for o in orders:
        if o["status"] == "delivered" and "2026-12-01" <= ist_date(o["placed_at"]) <= "2026-12-07":
            py[o["city"]] += o["amount"]
    ok = all(abs(py[r[0]] - r[1]) < 0.01 for r in share) and abs(sum(float(r[2]) for r in share) - 100) < 0.3
    show(2, "T-SQL: revenue share by city with AT TIME ZONE", ok,
         "\n".join(f"{r[0]:10s} ₹{r[1]:>10,.2f}  {float(r[2]):5.1f}%" for r in share))

# 3. KQL: orders per city per IST day with bin() and a time-zone shift
k = kusto()
k.execute_mgmt("NetDefaultDB", ".drop table ExOrders ifexists")
k.execute_mgmt("NetDefaultDB", ".create table ExOrders (OrderId: long, City: string, Status: string, Amount: real, PlacedAt: datetime)")
body = "\n".join(f"{o['order_id']},{o['city']},{o['status']},{o['amount']},{o['placed_at']}" for o in orders)
k.execute_mgmt("NetDefaultDB", f".ingest inline into table ExOrders <|\n{body}")
rows = [list(r) for r in k.execute("NetDefaultDB", """ExOrders
    | where Status == 'delivered'
    | summarize Orders = count(), Revenue = round(sum(Amount), 2) by Day = format_datetime(datetime_utc_to_local(PlacedAt, 'Asia/Kolkata'), 'yyyy-MM-dd')
    | order by Day asc""").primary_results[0]]
pyd = defaultdict(lambda: [0, 0.0])
for o in orders:
    if o["status"] == "delivered":
        pyd[ist_date(o["placed_at"])][0] += 1
        pyd[ist_date(o["placed_at"])][1] += o["amount"]
ok = all(pyd[r[0]][0] == r[1] and abs(pyd[r[0]][1] - r[2]) < 0.01 for r in rows) and len(rows) == len(pyd)
show(3, "KQL: delivered orders and revenue per IST day", ok,
     "\n".join(f"{r[0]}  {r[1]:4d} orders  ₹{r[2]:,.2f}" for r in rows))

# 4. KQL: top 3 hours by orders with top / render-free output
rows = [list(r) for r in k.execute("NetDefaultDB", """ExOrders
    | extend LocalHour = datetime_part('hour', datetime_utc_to_local(PlacedAt, 'Asia/Kolkata'))
    | summarize Orders = count() by LocalHour | top 3 by Orders desc""").primary_results[0]]
hours = Counter(datetime.fromisoformat(o["placed_at"]).astimezone(IST).hour for o in orders)
ok = [(r[0], r[1]) for r in rows] == hours.most_common(3)
show(4, "KQL: busiest 3 IST hours", ok, "\n".join(f"{r[0]:02d}:00 IST  {r[1]} orders" for r in rows))

# 5. Delta: time travel to undo a bad update (delta-rs)
import shutil  # noqa: E402

import pyarrow as pa  # noqa: E402
from deltalake import DeltaTable, write_deltalake  # noqa: E402

p = ROOT / "data" / "ex5_orders"
shutil.rmtree(p, ignore_errors=True)
write_deltalake(str(p), pa.Table.from_pylist([{"order_id": o["order_id"], "status": o["status"]} for o in orders]))
DeltaTable(str(p)).update(updates={"status": "'cancelled'"})          # the bad UPDATE: no WHERE clause
bad = Counter(pa.table(DeltaTable(str(p)).to_pyarrow_dataset().to_table())["status"].to_pylist())
dt = DeltaTable(str(p))
dt.restore(0)
fixed = Counter(pa.table(DeltaTable(str(p)).to_pyarrow_dataset().to_table())["status"].to_pylist())
ok = fixed == Counter(o["status"] for o in orders) and bad == {"cancelled": len(orders)}
show(5, "Delta: undo an UPDATE without WHERE with RESTORE", ok,
     f"after the bad update: {dict(bad)}\nafter RESTORE TO VERSION 0: {dict(fixed)}\nhistory: "
     + ", ".join(f"v{h['version']} {h['operation']}" for h in DeltaTable(str(p)).history()))

# 6. T-SQL RLS: a FINANCE role that sees all cities but no phone numbers
with sql_conn("foodrun_ex") as c:
    cur = c.cursor()
    cur.execute("CREATE TABLE dbo.customers (customer_id INT PRIMARY KEY, city NVARCHAR(30), "
                "phone VARCHAR(15) MASKED WITH (FUNCTION = 'default()'))")
    customers = {o["customer_id"]: (o["customer_id"], o["city"], f"98{o['customer_id']:08d}") for o in orders}
    cur.executemany("INSERT dbo.customers VALUES (%d, %s, %s)", list(customers.values())[:50])
    cur.execute("CREATE ROLE finance")
    cur.execute("GRANT SELECT ON dbo.customers TO finance")
    cur.execute("CREATE USER priya WITHOUT LOGIN")
    cur.execute("ALTER ROLE finance ADD MEMBER priya")
    cur.execute("EXECUTE AS USER = 'priya'")
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT city), MIN(phone) FROM dbo.customers")
    r = cur.fetchone()
    try:
        cur.execute("UPDATE dbo.customers SET city = 'X' WHERE customer_id = -1")
        write = "allowed"
    except Exception:  # noqa: BLE001
        write = "denied"
    cur.execute("REVERT")
show(6, "T-SQL: finance role reads all rows, masked phones, no writes", r[0] == 50 and r[2] == "xxxx" and write == "denied",
     f"priya (finance): {r[0]} customers, {r[1]} cities, phone shown as {r[2]!r}, UPDATE {write}")

print(f"\nSummary: {sum(ok for _, ok in RESULTS)} of {len(RESULTS)} exercises check out")
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)
