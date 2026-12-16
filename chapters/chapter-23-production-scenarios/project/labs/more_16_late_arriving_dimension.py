"""Scenario: yesterday's revenue by restaurant is 4% lower than the order total. New restaurants' orders
arrived before the restaurant dimension row, and an inner join dropped them. Fix: unknown member + reprocess."""
import duckdb

con = duckdb.connect()
con.execute("CREATE TABLE dim_restaurant AS SELECT range AS restaurant_id, 'R' || range AS name FROM range(1, 97)")
con.execute("""CREATE TABLE fct_orders AS SELECT range AS order_id, 1 + (range % 100) AS restaurant_id, 400.0::DOUBLE AS amount
               FROM range(10000)""")                                  # restaurants 97-100 onboarded today
inner = con.execute("SELECT sum(amount) FROM fct_orders JOIN dim_restaurant USING (restaurant_id)").fetchone()[0]
total = con.execute("SELECT sum(amount) FROM fct_orders").fetchone()[0]
print(f"orders total {total:,.0f}; inner join to dimension {inner:,.0f}  ({1 - inner / total:.0%} missing)")
con.execute("INSERT INTO dim_restaurant VALUES (-1, 'Unknown (pending)')")
con.execute("""CREATE TABLE fct_fixed AS SELECT o.*, coalesce(d.restaurant_id, -1) AS restaurant_key
               FROM fct_orders o LEFT JOIN dim_restaurant d USING (restaurant_id)""")
for unknown, n, amt in con.execute("SELECT restaurant_key = -1, count(*), sum(amount) FROM fct_fixed GROUP BY 1 ORDER BY 1").fetchall():
    print(f"{'unknown member (-1)' if unknown else 'known restaurants'}: {n:,} orders, {amt:,.0f}")
con.execute("INSERT INTO dim_restaurant SELECT range, 'R' || range FROM range(97, 101)")   # dimension catches up
con.execute("""UPDATE fct_fixed SET restaurant_key = d.restaurant_id FROM dim_restaurant d
               WHERE fct_fixed.restaurant_key = -1 AND d.restaurant_id = fct_fixed.restaurant_id""")
left = con.execute("SELECT count(*) FROM fct_fixed WHERE restaurant_key = -1").fetchone()[0]
print(f"after the dimension arrives and unknowns are re-keyed: {left} rows still unknown; totals match: "
      f"{con.execute('SELECT sum(amount) FROM fct_fixed').fetchone()[0] == total}")
print("Rule: facts never disappear because a dimension is late; LEFT JOIN + unknown member + a reprocessing step;"
      " alert when unknowns stay above zero for more than a day.")
