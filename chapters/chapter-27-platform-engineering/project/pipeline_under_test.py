"""A small FoodRun pipeline used by lab 04 to demonstrate the testing pyramid.
Set PIPELINE_BUG=refund_sign | inner_join to inject a bug (the lab does this)."""
import os

import duckdb

BUG = os.environ.get("PIPELINE_BUG", "")
CITY_ALIASES = {"bangalore": "Bengaluru", "bombay": "Mumbai", "new delhi": "Delhi"}


def net_amount(event_type, amount):
    if event_type == "delivered":
        return amount
    if event_type == "refunded":
        return amount if BUG == "refund_sign" else -amount
    return 0.0


def normalise_city(raw):
    if raw is None:
        return None
    s = " ".join(raw.strip().split())
    return CITY_ALIASES.get(s.lower(), s.title())


def run(orders_csv, restaurants_csv):
    """Returns (silver orders DataFrame, gold city revenue DataFrame)."""
    con = duckdb.connect()
    con.create_function("net_amount", net_amount, ["VARCHAR", "DOUBLE"], "DOUBLE")
    con.create_function("normalise_city", normalise_city, ["VARCHAR"], "VARCHAR")
    join = "JOIN" if BUG == "inner_join" else "LEFT JOIN"
    silver = con.execute(f"""
        SELECT o.event_id, o.order_id, o.type, normalise_city(o.city) AS city, o.restaurant_id,
               r.cuisine, net_amount(o.type, o.amount) AS net
        FROM read_csv_auto('{orders_csv}') o
        {join} read_csv_auto('{restaurants_csv}') r USING (restaurant_id)
        ORDER BY o.event_id""").df()
    con.register("silver", silver)
    gold = con.execute("SELECT city, ROUND(SUM(net), 2) AS net_revenue FROM silver GROUP BY city ORDER BY city").df()
    return silver, gold
