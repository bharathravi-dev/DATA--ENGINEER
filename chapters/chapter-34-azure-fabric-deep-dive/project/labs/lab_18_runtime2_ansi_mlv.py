"""Lab 18: get a notebook ready for Fabric Runtime 2.0, run locally with Spark 4 + Delta Lake.

Runtime 2.0 moves Fabric from Spark 3.5 to Spark 4.x. The change most likely to break
an old notebook is ANSI SQL mode, which is now on. Local Spark here is 4.0; Runtime 2.0
runs 4.1. Everything in this lab behaves the same on both.

1. ANSI mode: bad casts, divide by zero and overflow now fail; try_cast / try_divide; the old setting
2. Pre-upgrade scan: count the rows in an old feed that would break a Runtime 2.0 run, then fix the code
3. VARIANT: keep semi-structured order JSON in one column and read fields from it
4. Materialized lake views: the Fabric SQL (NOT RUN, needs Fabric), emulated with CTAS + Delta constraints

    python labs/lab_18_runtime2_ansi_mlv.py
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import LAKE, make_orders, spark  # noqa: E402


def error_class(e: Exception) -> str:
    """The error class Spark 4 puts in square brackets at the start of the message."""
    get = getattr(e, "getCondition", None) or getattr(e, "getErrorClass", None)
    name = get() if get else None
    if name:
        return name
    found = re.search(r"\[([A-Z][A-Z0-9_]+)\]", str(e))
    return found.group(1) if found else type(e).__name__


def try_sql(s, sql: str) -> str:
    try:
        return repr(s.sql(sql).collect()[0][0])
    except Exception as e:  # noqa: BLE001: showing the error is the point
        return f"ERROR {error_class(e)}"


def step1_ansi(s) -> None:
    print("1. ANSI mode")
    print(f"   spark.sql.ansi.enabled = {s.conf.get('spark.sql.ansi.enabled')}   (Spark {s.version})")
    checks = [
        ("CAST('₹250' AS INT)", "try_cast('₹250' AS INT)"),
        ("120 / 0", "try_divide(120, 0)"),
        ("2147483647 + 1", "try_add(2147483647, 1)"),
    ]
    print(f"   {'expression':<22}{'ANSI on (Runtime 2.0)':<32}{'safe version':<26}result")
    for bad, safe in checks:
        print(f"   {bad:<22}{try_sql(s, 'SELECT ' + bad):<32}{safe:<26}{try_sql(s, 'SELECT ' + safe)}")
    s.conf.set("spark.sql.ansi.enabled", "false")
    print("   with spark.sql.ansi.enabled = false (how Runtime 1.3 behaved):")
    for bad, _ in checks:
        print(f"   {bad:<22}{try_sql(s, 'SELECT ' + bad)}")
    s.conf.set("spark.sql.ansi.enabled", "true")
    print("   ANSI back on. Turning it off hides bad data instead of fixing it.")


def step2_scan(s) -> None:
    print("\n2. Pre-upgrade scan of an old restaurant payout feed")
    rows = [("R101", "Udupi Upahar", "18450.00", "123"), ("R102", "Punjab Dhaba", "₹9,800", "61"),
            ("R103", "Chettinad Mess", "", "40"), ("R104", "Biryani House", "N/A", "0"),
            ("R105", "Dosa Corner", "7310.50", "0"), ("R106", "Pizza Point", "12999.99", "88")]
    s.createDataFrame(rows, "restaurant_id string, name string, payout string, orders string") \
        .createOrReplaceTempView("payout_feed")
    old_sql = "SELECT restaurant_id, CAST(payout AS DECIMAL(12,2)) / CAST(orders AS INT) AS per_order FROM payout_feed"
    print(f"   old notebook query: {old_sql}")
    try:
        s.sql(old_sql).collect()
        print("   ran without errors")
    except Exception as e:  # noqa: BLE001
        print(f"   on Runtime 2.0 it stops with: {error_class(e)}")
    scan = s.sql("""
        SELECT
          SUM(CASE WHEN payout <> '' AND try_cast(payout AS DECIMAL(12,2)) IS NULL THEN 1 ELSE 0 END) AS bad_amount,
          SUM(CASE WHEN payout = '' THEN 1 ELSE 0 END)                                                 AS empty_amount,
          SUM(CASE WHEN try_cast(orders AS INT) = 0 THEN 1 ELSE 0 END)                                 AS zero_orders,
          COUNT(*)                                                                                     AS total
        FROM payout_feed""").collect()[0]
    print(f"   scan: {scan.bad_amount} bad amounts, {scan.empty_amount} empty, {scan.zero_orders} with 0 orders, "
          f"out of {scan.total} rows")
    fixed = s.sql("""
        SELECT restaurant_id, name,
               try_cast(regexp_replace(payout, '[₹,]', '') AS DECIMAL(12,2)) AS payout,
               try_divide(try_cast(regexp_replace(payout, '[₹,]', '') AS DECIMAL(12,2)),
                          try_cast(orders AS INT)) AS per_order
        FROM payout_feed ORDER BY restaurant_id""").collect()
    print("   fixed query (strip ₹ and commas, try_cast, try_divide):")
    for r in fixed:
        per = "NULL" if r.per_order is None else f"{r.per_order:.2f}"
        pay = "NULL" if r.payout is None else f"{r.payout}"
        print(f"   {r.restaurant_id}  {r.name:<15} payout {pay:>9}  per_order {per:>7}")
    quarantined = [r.restaurant_id for r in fixed if r.payout is None]
    print(f"   quarantine for a human to check: {', '.join(quarantined)}")


def step3_variant(s) -> None:
    print("\n3. VARIANT for semi-structured order JSON")
    orders = make_orders(days=1)[:5]
    payloads = [(o["order_id"], json.dumps({"city": o["city"], "status": o["status"], "items": o["items"],
                                             **({"coupon": "FIRST50"} if i == 2 else {})}))
                for i, o in enumerate(orders)]
    s.createDataFrame(payloads, "order_id long, raw string").createOrReplaceTempView("raw_orders")
    s.sql("CREATE OR REPLACE TEMP VIEW v_orders AS SELECT order_id, parse_json(raw) AS payload FROM raw_orders")
    print(f"   column type: {s.table('v_orders').schema['payload'].dataType.simpleString()}")
    out = s.sql("""
        SELECT order_id,
               variant_get(payload, '$.city', 'string')         AS city,
               variant_get(payload, '$.items[0].sku', 'string') AS first_sku,
               try_variant_get(payload, '$.coupon', 'string')   AS coupon
        FROM v_orders ORDER BY order_id""").collect()
    for r in out:
        print(f"   {r.order_id}  {r.city:<10} first item {r.first_sku:<17} coupon {r.coupon}")
    print("   the new 'coupon' field needed no schema change; orders without it return NULL")


MLV_SQL = """\
   -- Fabric Spark SQL (NOT RUN: needs a Fabric lakehouse) ⚠️ VERIFY the exact syntax in the docs
   CREATE MATERIALIZED LAKE VIEW IF NOT EXISTS silver.orders_clean
   (CONSTRAINT amount_positive CHECK (amount > 0) ON MISMATCH DROP)
   AS SELECT order_id, city, status, CAST(amount AS DECIMAL(12,2)) AS amount
      FROM bronze.orders;
   CREATE MATERIALIZED LAKE VIEW IF NOT EXISTS gold.daily_city_sales
   AS SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
      FROM silver.orders_clean WHERE status = 'delivered' GROUP BY city;"""


def step4_mlv(s) -> None:
    print("\n4. Materialized lake views")
    print(MLV_SQL)
    print("   local emulation: CTAS for each view, run in dependency order, constraints checked by Delta")
    shutil.rmtree(LAKE / "Tables" / "lab18", ignore_errors=True)
    s.sql("DROP DATABASE IF EXISTS lab18 CASCADE")
    s.sql(f"CREATE DATABASE lab18 LOCATION '{LAKE / 'Tables' / 'lab18'}'")
    orders = make_orders(days=1)
    rows = [(o["order_id"], o["city"], o["status"], o["amount"]) for o in orders]
    rows += [(9001, "Pune", "delivered", 0.0), (9002, "Chennai", "delivered", -45.0)]  # two bad rows
    s.createDataFrame(rows, "order_id long, city string, status string, amount double") \
        .write.format("delta").saveAsTable("lab18.bronze_orders")
    print(f"   bronze_orders: {s.table('lab18.bronze_orders').count()} rows (2 with amount <= 0)")

    def refresh_silver() -> None:   # ON MISMATCH DROP: keep good rows, count the dropped ones
        src = "SELECT order_id, city, status, CAST(amount AS DECIMAL(12,2)) AS amount FROM lab18.bronze_orders"
        s.sql(f"CREATE OR REPLACE TABLE lab18.orders_clean USING delta AS {src} WHERE amount > 0")
        dropped = s.sql(f"SELECT COUNT(*) FROM ({src}) WHERE NOT (amount > 0)").collect()[0][0]
        print(f"   refresh orders_clean: {s.table('lab18.orders_clean').count()} rows, {dropped} dropped by amount_positive")

    def refresh_gold() -> None:
        s.sql("""CREATE OR REPLACE TABLE lab18.daily_city_sales USING delta AS
                 SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
                 FROM lab18.orders_clean WHERE status = 'delivered' GROUP BY city""")
        print("   refresh daily_city_sales:")
        for r in s.sql("SELECT * FROM lab18.daily_city_sales ORDER BY city").collect():
            print(f"     {r.city:<10} {r.orders:>4} orders  ₹{r.revenue:>10,.2f}")

    for step in (refresh_silver, refresh_gold):   # dependency order: silver before gold
        step()

    print("   ON MISMATCH FAIL instead: a Delta CHECK constraint rejects the whole write")
    s.sql("ALTER TABLE lab18.orders_clean ADD CONSTRAINT amount_positive CHECK (amount > 0)")
    try:
        s.sql("INSERT INTO lab18.orders_clean VALUES (9003, 'Hyderabad', 'delivered', -10.00)")
        print("   insert accepted")
    except Exception as e:  # noqa: BLE001
        print(f"   insert of amount -10.00 stopped with: {error_class(e)}")
    print(f"   orders_clean still has {s.table('lab18.orders_clean').count()} rows")


def main() -> None:
    s = spark("lab18-runtime2")
    # The errors below are expected: keep Spark's own error logs out of the output.
    s.sparkContext.setLogLevel("OFF")
    logging.getLogger("SQLQueryContextLogger").setLevel(logging.CRITICAL)
    step1_ansi(s)
    step2_scan(s)
    step3_variant(s)
    step4_mlv(s)
    s.stop()
    print("\nDone: ANSI errors caught and fixed, VARIANT read, two lake views refreshed in order.")


if __name__ == "__main__":
    main()
