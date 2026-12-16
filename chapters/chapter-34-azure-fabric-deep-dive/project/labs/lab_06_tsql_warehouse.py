"""Lab 06: T-SQL for a Fabric Warehouse / Azure SQL, on SQL Server 2022.

Fabric Warehouse speaks T-SQL (with some differences, see lesson 06). This lab:
1. Builds a small star schema from the OLTP orders (dim_date, dim_city, fact_orders)
2. Answers BI questions with window functions (running total, rank, share of total)
3. Upserts late changes with MERGE, twice (rerun-safe)
4. Row-level security: a security policy so a city manager sees only their cities
5. Dynamic data masking: phone numbers masked for analysts, visible to support
Each result is checked against Python.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ist_date, make_orders, sql_conn  # noqa: E402

DB = "foodrun_dw"


def q(cur, sql, params=None):
    cur.execute(sql, params) if params else cur.execute(sql)
    return cur.fetchall()


def main() -> dict:
    orders = make_orders()
    with sql_conn() as c:
        cur = c.cursor()
        cur.execute(f"IF DB_ID('{DB}') IS NOT NULL BEGIN ALTER DATABASE {DB} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                    f"DROP DATABASE {DB}; END")
        cur.execute(f"CREATE DATABASE {DB}")
    res = {}
    with sql_conn(DB) as c:
        cur = c.cursor()
        cur.execute("CREATE SCHEMA stg")
        cur.execute("""CREATE TABLE stg.orders (order_id BIGINT, customer_id INT, city NVARCHAR(30), status NVARCHAR(20),
                       amount DECIMAL(12,2), placed_at DATETIME2, phone VARCHAR(15))""")
        cur.executemany("INSERT stg.orders VALUES (%d,%d,%s,%s,%s,%s,%s)",
                        [(o["order_id"], o["customer_id"], o["city"], o["status"], o["amount"], o["placed_at"][:19],
                          f"98{o['customer_id']:08d}") for o in orders])

        # 1. star schema (Fabric Warehouse: CREATE TABLE ... AS SELECT; SQL Server: SELECT ... INTO)
        cur.execute("CREATE SCHEMA dw")
        cur.execute("""SELECT DISTINCT CAST(SWITCHOFFSET(CAST(placed_at AS DATETIMEOFFSET), '+05:30') AS DATE) AS date_key
                       INTO dw.dim_date FROM stg.orders""")
        cur.execute("""SELECT ROW_NUMBER() OVER (ORDER BY city) AS city_key, city,
                              CASE WHEN city IN ('Chennai', 'Bengaluru', 'Hyderabad') THEN 'South' ELSE 'West' END AS region
                       INTO dw.dim_city FROM (SELECT DISTINCT city FROM stg.orders) c""")
        cur.execute("""SELECT o.order_id, d.date_key, c.city_key, o.customer_id, o.status, o.amount, o.phone
                       INTO dw.fact_orders
                       FROM stg.orders o
                       JOIN dw.dim_city c ON c.city = o.city
                       JOIN dw.dim_date d ON d.date_key = CAST(SWITCHOFFSET(CAST(o.placed_at AS DATETIMEOFFSET), '+05:30') AS DATE)""")
        cur.execute("ALTER TABLE dw.fact_orders ALTER COLUMN order_id BIGINT NOT NULL")
        cur.execute("ALTER TABLE dw.fact_orders ADD CONSTRAINT pk_fact PRIMARY KEY (order_id)")
        n = q(cur, "SELECT COUNT(*) FROM dw.fact_orders")[0][0]
        print(f"1) star schema: dim_date {q(cur, 'SELECT COUNT(*) FROM dw.dim_date')[0][0]} rows, "
              f"dim_city {q(cur, 'SELECT COUNT(*) FROM dw.dim_city')[0][0]}, fact_orders {n}")

        # 2. window functions
        rows = q(cur, """
            WITH daily AS (
              SELECT d.date_key, c.city, SUM(f.amount) AS revenue
              FROM dw.fact_orders f JOIN dw.dim_city c ON c.city_key = f.city_key
              JOIN dw.dim_date d ON d.date_key = f.date_key
              WHERE f.status = 'delivered' GROUP BY d.date_key, c.city)
            SELECT date_key, city, revenue,
                   SUM(revenue) OVER (PARTITION BY city ORDER BY date_key ROWS UNBOUNDED PRECEDING) AS running,
                   RANK() OVER (PARTITION BY date_key ORDER BY revenue DESC) AS rnk,
                   CAST(100.0 * revenue / SUM(revenue) OVER (PARTITION BY date_key) AS DECIMAL(5,1)) AS share_pct
            FROM daily ORDER BY date_key, rnk""")
        print("2) day 1 by city (rank, share, running total):")
        for r in rows[:4]:
            print(f"     {r[0]} {r[1]:10s} ₹{float(r[2]):>9,.2f}  rank {r[4]}  {float(r[5]):5.1f}%  running ₹{float(r[3]):,.2f}")
        py = defaultdict(float)
        for o in orders:
            if o["status"] == "delivered":
                py[o["city"]] += o["amount"]
        last = {r[1]: float(r[3]) for r in rows}         # running total on the last day = city total
        res["running_ok"] = all(abs(last[c] - py[c]) < 0.01 for c in py)
        print(f"   running totals on the last day equal Python city totals: {res['running_ok']}")

        # 3. MERGE late changes
        delivered = [o["order_id"] for o in orders if o["status"] == "delivered"][:4]
        cur.execute("CREATE TABLE stg.changes (order_id BIGINT, status NVARCHAR(20))")
        cur.executemany("INSERT stg.changes VALUES (%d, %s)", [(oid, "refunded") for oid in delivered])
        counts = []
        for run in (1, 2):
            r = q(cur, """
                DECLARE @out TABLE (action NVARCHAR(10));
                MERGE dw.fact_orders AS t
                USING stg.changes AS s ON t.order_id = s.order_id
                WHEN MATCHED AND t.status <> s.status THEN UPDATE SET status = s.status
                OUTPUT $action INTO @out;
                SELECT COUNT(*) FROM @out;""")
            counts.append(r[0][0])
            print(f"3) MERGE run {run}: {r[0][0]} rows updated")
        res["merge"] = counts

        # 4. row-level security + 5. dynamic data masking
        cur.execute("CREATE USER meera WITHOUT LOGIN")       # south region manager
        cur.execute("CREATE USER arjun WITHOUT LOGIN")       # support agent
        cur.execute("CREATE TABLE dw.city_access (user_name SYSNAME, city NVARCHAR(30))")
        cur.execute("INSERT dw.city_access VALUES ('meera', 'Chennai'), ('meera', 'Bengaluru'), ('arjun', 'Pune'),"
                    " ('arjun', 'Chennai'), ('arjun', 'Bengaluru'), ('arjun', 'Hyderabad')")
        cur.execute("CREATE SCHEMA sec")
        cur.execute("""CREATE FUNCTION sec.fn_city_filter(@city_key INT)
                       RETURNS TABLE WITH SCHEMABINDING AS
                       RETURN SELECT 1 AS ok FROM dw.dim_city c JOIN dw.city_access a ON a.city = c.city
                              WHERE c.city_key = @city_key AND (a.user_name = USER_NAME() OR USER_NAME() = 'dbo')""")
        cur.execute("""CREATE SECURITY POLICY sec.city_policy
                       ADD FILTER PREDICATE sec.fn_city_filter(city_key) ON dw.fact_orders WITH (STATE = ON)""")
        cur.execute("ALTER TABLE dw.fact_orders ALTER COLUMN phone ADD MASKED WITH (FUNCTION = 'partial(0,\"XXXXXX\",4)')")
        for u in ("meera", "arjun"):
            cur.execute(f"GRANT SELECT ON SCHEMA::dw TO {u}")
        cur.execute("GRANT UNMASK ON dw.fact_orders(phone) TO arjun")
        print("4-5) the same query as each user:")
        seen = {}
        for u in ("dbo", "meera", "arjun"):
            sql = """SELECT c.city, COUNT(*) FROM dw.fact_orders f JOIN dw.dim_city c ON c.city_key = f.city_key
                     GROUP BY c.city ORDER BY c.city"""
            if u != "dbo":
                cur.execute(f"EXECUTE AS USER = '{u}'")
            rows = q(cur, sql)
            phone = q(cur, "SELECT TOP 1 phone FROM dw.fact_orders ORDER BY order_id")[0][0]
            if u != "dbo":
                cur.execute("REVERT")
            seen[u] = (rows, phone)
            cities = ", ".join(f"{r[0]} {r[1]}" for r in rows)
            print(f"     {u:6s} {cities:56s} phone: {phone}")
        res["rls"] = {u: [r[0] for r in v[0]] for u, v in seen.items()}
        res["masked"] = seen["meera"][1]
        res["unmasked"] = seen["arjun"][1]
    return res


if __name__ == "__main__":
    main()
