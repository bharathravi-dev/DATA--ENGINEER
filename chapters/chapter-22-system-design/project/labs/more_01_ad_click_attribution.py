"""More designs 01: ad-click attribution with dedup and bot filtering (DuckDB, scaled down).

FoodRun runs restaurant ads. Restaurants pay per attributed order, so double counting is money.
"""
import random
from datetime import datetime, timedelta

import duckdb
import pandas as pd

rnd = random.Random(22)
START = datetime(2026, 12, 1)
con = duckdb.connect()

# impressions -> clicks (with client retries and one bot) -> orders
clicks, orders = [], []
for i in range(60_000):
    user, ad = rnd.randint(1, 20_000), rnd.randint(1, 300)
    ts = START + timedelta(seconds=rnd.randint(0, 14 * 86400))
    cid = f"c{i}"
    clicks.append((cid, user, ad, ts))
    if rnd.random() < 0.08:                                        # client retry: same click_id resent
        clicks.append((cid, user, ad, ts + timedelta(seconds=rnd.randint(1, 20))))
for j in range(3_000):                                            # a bot: one "user", thousands of clicks
    clicks.append((f"b{j}", 99_999, rnd.randint(1, 300), START + timedelta(seconds=j * 3)))
for k in range(9_000):
    user = rnd.randint(1, 20_000)
    ts = START + timedelta(seconds=rnd.randint(0, 14 * 86400))
    orders.append((f"o{k}", user, ts, round(rnd.uniform(150, 1200), 2)))
clicks_df = pd.DataFrame(clicks, columns=["click_id", "user_id", "ad_id", "ts"])
orders_df = pd.DataFrame(orders, columns=["order_id", "user_id", "ts", "amount"])
con.execute("CREATE TABLE clicks AS SELECT * FROM clicks_df")
con.execute("CREATE TABLE orders AS SELECT * FROM orders_df")

print("== Raw ==")
print(con.execute("SELECT count(*) clicks, count(DISTINCT click_id) distinct_clicks FROM clicks").fetchone(),
      "orders:", con.execute("SELECT count(*), round(sum(amount), 2) FROM orders").fetchone())

# naive: join every click in the 7 days before the order -> one order counted once per click
naive = con.execute("""SELECT count(*), round(sum(o.amount), 2) FROM orders o JOIN clicks c
    ON c.user_id = o.user_id AND c.ts <= o.ts AND c.ts > o.ts - INTERVAL 7 DAY""").fetchone()

# correct: dedupe clicks, drop bots (>30 clicks in any hour), last click wins, each order once
con.execute("""CREATE TABLE clean_clicks AS
    WITH d AS (SELECT * FROM clicks QUALIFY row_number() OVER (PARTITION BY click_id ORDER BY ts) = 1),
    bots AS (SELECT user_id FROM d GROUP BY user_id, date_trunc('hour', ts) HAVING count(*) > 30)
    SELECT * FROM d WHERE user_id NOT IN (SELECT user_id FROM bots)""")
con.execute("""CREATE TABLE attributed AS
    SELECT o.order_id, o.amount, c.ad_id, c.click_id FROM orders o JOIN clean_clicks c
      ON c.user_id = o.user_id AND c.ts <= o.ts AND c.ts > o.ts - INTERVAL 7 DAY
    QUALIFY row_number() OVER (PARTITION BY o.order_id ORDER BY c.ts DESC) = 1""")
correct = con.execute("SELECT count(*), round(sum(amount), 2) FROM attributed").fetchone()
dups = con.execute("SELECT count(*) - count(DISTINCT click_id) FROM clicks WHERE click_id LIKE 'c%'").fetchone()[0]
bot = con.execute("SELECT count(*) FROM clicks WHERE user_id = 99999").fetchone()[0]
print(f"\nDuplicate click events removed: {dups}; bot clicks removed: {bot}")
print(f"Naive join (every click):       {naive[0]} attributions, revenue {naive[1]:,}")
print(f"Last-click, deduped, no bots:   {correct[0]} attributions, revenue {correct[1]:,}")
print(f"Naive over-attributes by {naive[1] / correct[1] - 1:.0%}; every attributed order appears once: "
      f"{con.execute('SELECT count(*) = count(DISTINCT order_id) FROM attributed').fetchone()[0]}")

# linear multi-touch: split each order across all its clean clicks; still sums to the same revenue
lin = con.execute("""WITH t AS (SELECT o.order_id, o.amount, c.ad_id FROM orders o JOIN clean_clicks c
    ON c.user_id = o.user_id AND c.ts <= o.ts AND c.ts > o.ts - INTERVAL 7 DAY)
    SELECT round(sum(amount / cnt), 2) FROM (SELECT *, count(*) OVER (PARTITION BY order_id) cnt FROM t)""").fetchone()[0]
print(f"Linear multi-touch credit total: {lin:,} (equals last-click total: {abs(lin - correct[1]) < 0.05})")
print("\nTop 3 ads by last-click revenue:")
for r in con.execute("SELECT ad_id, count(*), round(sum(amount), 2) r FROM attributed GROUP BY 1 ORDER BY r DESC LIMIT 3").fetchall():
    print("  ad", r[0], "orders", r[1], "revenue", r[2])
