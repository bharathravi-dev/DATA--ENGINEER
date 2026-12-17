"""Lab 05: a data warehouse for an e-commerce company (FoodRun's marketplace). OLTP tables -> a star schema with
an SCD2 customer dimension, a date dimension and an order-line fact at a declared grain; then the business
questions, and a reconciliation that proves the fact table matches the source."""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402

from common import CITIES, title  # noqa: E402

rnd = random.Random(5)
con = duckdb.connect()
title("1. OLTP source (normalised, current state only)")
con.execute("CREATE TABLE customers (customer_id INT, name TEXT, city TEXT, tier TEXT, updated_at DATE)")
con.execute("CREATE TABLE customer_changes (customer_id INT, city TEXT, tier TEXT, changed_at DATE)")
con.execute("CREATE TABLE products (product_id INT, name TEXT, category TEXT, price DOUBLE)")
con.execute("CREATE TABLE orders (order_id INT, customer_id INT, order_date DATE, status TEXT)")
con.execute("CREATE TABLE order_items (order_id INT, product_id INT, qty INT, unit_price DOUBLE, discount DOUBLE)")
cats = ["biryani", "pizza", "dosa", "burger", "dessert"]
con.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", [(p, f"Item {p}", cats[p % 5], 80 + 20 * (p % 15)) for p in range(1, 61)])
cust = {c: (rnd.choice(CITIES), "silver") for c in range(1, 801)}
changes = []
for c in rnd.sample(list(cust), 120):                         # 120 customers move city or get upgraded in March
    when = date(2026, 3, 1) + timedelta(days=rnd.randint(5, 25))
    changes.append((c, rnd.choice(CITIES), "gold", when))
con.executemany("INSERT INTO customer_changes VALUES (?, ?, ?, ?)", changes)
orders, items, oid = [], [], 0
for d in range(31):
    for _ in range(rnd.randint(150, 250)):
        oid += 1
        orders.append((oid, rnd.randint(1, 800), date(2026, 3, 1) + timedelta(days=d), rnd.choices(["delivered", "cancelled"], [93, 7])[0]))
        for p in rnd.sample(range(1, 61), rnd.randint(1, 4)):
            items.append((oid, p, rnd.randint(1, 3), 80 + 20 * (p % 15), rnd.choice([0, 0, 0, 0.1])))
con.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", orders)
con.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", items)
final = {c: v for c, v in cust.items()}
for c, city, tier, _ in changes:
    final[c] = (city, tier)
con.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, DATE '2026-03-31')", [(c, f"Customer {c}", *v) for c, v in final.items()])
print(f"  {len(orders):,} orders, {len(items):,} order items, 800 customers (120 changed city/tier during March), 60 products")

title("2. star schema: declare the grain first")
print("  fact_order_line: one row per order line (order_id, product_id). Additive measures: qty, gross, discount, net.")
con.execute("""CREATE TABLE dim_date AS SELECT d::DATE AS date_key, dayname(d) AS day_name, isodow(d) >= 6 AS is_weekend,
               week(d) AS iso_week, month(d) AS month FROM range(DATE '2026-03-01', DATE '2026-04-01', INTERVAL 1 DAY) t(d)""")
# The OLTP customers table only holds the current city/tier. History comes from the 03-01 snapshot plus the change
# capture (CDC, lab 04): without it, the old values are gone and SCD2 is impossible.
con.execute("CREATE TABLE customers_snapshot_0301 (customer_id INT, city TEXT, tier TEXT)")
con.executemany("INSERT INTO customers_snapshot_0301 VALUES (?, ?, ?)", [(c, *v) for c, v in cust.items()])
con.execute("""CREATE TABLE dim_customer AS
  WITH versions AS (
    SELECT customer_id, city, tier, DATE '2000-01-01' AS valid_from FROM customers_snapshot_0301
    UNION ALL SELECT customer_id, city, tier, changed_at FROM customer_changes)
  SELECT row_number() OVER (ORDER BY customer_id, valid_from) AS customer_sk, customer_id, city, tier, valid_from,
         coalesce(lead(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) - 1, DATE '9999-12-31') AS valid_to
  FROM versions""")
con.execute("CREATE TABLE dim_product AS SELECT product_id AS product_sk, product_id, name, category FROM products")
con.execute("""CREATE TABLE fact_order_line AS
  SELECT o.order_id, o.order_date AS date_key, dc.customer_sk, i.product_id AS product_sk, o.status,
         i.qty, i.qty * i.unit_price AS gross, round(i.qty * i.unit_price * i.discount, 2) AS discount,
         round(i.qty * i.unit_price * (1 - i.discount), 2) AS net
  FROM orders o JOIN order_items i USING (order_id)
  JOIN dim_customer dc ON dc.customer_id = o.customer_id AND o.order_date BETWEEN dc.valid_from AND dc.valid_to""")
for t in ("dim_date", "dim_customer", "dim_product", "fact_order_line"):
    print(f"  {t:16s} {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]:>6,} rows")

title("3. business questions")
print(con.execute("""SELECT dc.city, round(sum(net)) AS net_revenue, count(DISTINCT order_id) AS orders
                 FROM fact_order_line f JOIN dim_customer dc USING (customer_sk) WHERE status = 'delivered'
                 GROUP BY 1 ORDER BY 2 DESC""").df().to_string(index=False))
print(con.execute("""SELECT d.is_weekend, round(sum(net) / count(DISTINCT order_id), 1) AS avg_order_value
                 FROM fact_order_line f JOIN dim_date d USING (date_key) WHERE status = 'delivered' GROUP BY 1 ORDER BY 1""").df().to_string(index=False))
gold = con.execute("""SELECT dc.tier, round(sum(net)) FROM fact_order_line f JOIN dim_customer dc USING (customer_sk)
                      WHERE status = 'delivered' GROUP BY 1 ORDER BY 1""").fetchall()
print(f"  revenue by tier AT THE TIME OF THE ORDER (SCD2): {gold}")
t1 = con.execute("""SELECT c.tier, round(sum(qty * unit_price * (1 - discount))) FROM orders o JOIN order_items USING (order_id)
                    JOIN customers c USING (customer_id) WHERE status = 'delivered' GROUP BY 1 ORDER BY 1""").fetchall()
print(f"  same question with a type-1 (current values only) customer table:  {t1}")
print("  Type-1 credits every upgraded customer's earlier silver orders to gold. Which one is 'right' is a business")
print("  question; the design must make both answerable (SCD2 + current flag).")

title("4. reconciliation: the warehouse must match the source")
src = con.execute("SELECT round(sum(qty * unit_price * (1 - discount)), 2), count(*) FROM order_items").fetchone()
dw = con.execute("SELECT round(sum(net), 2), count(*) FROM fact_order_line").fetchone()
print(f"  source net {src[0]:,.2f} over {src[1]:,} lines; fact {dw[0]:,.2f} over {dw[1]:,} lines")
assert dw[1] == src[1] and abs(dw[0] - src[0]) < 1.0, "fact table lost or duplicated lines (check the SCD2 join ranges)"
print("  Row counts equal (no line lost or doubled by the SCD2 join); totals equal within rounding.")
