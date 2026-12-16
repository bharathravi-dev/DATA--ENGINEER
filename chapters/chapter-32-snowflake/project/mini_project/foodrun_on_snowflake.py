"""Mini project: FoodRun's order pipeline the Snowflake way (runs locally on fakesnow).

raw (stage + COPY INTO VARIANT) -> core (QUALIFY + MERGE, FLATTEN) -> marts (daily city revenue)
then a second, late file arrives (refunds + new orders + duplicates) and the same
statements run again: COPY skips the old file, MERGE applies only newer events,
and the marts are rebuilt. Every step is checked against plain Python.

On a real account the same SQL runs as: Snowpipe (auto-ingest) -> stream on raw ->
task running the MERGE -> dynamic table for the mart. See snowflake_sql/10_mini_project.sql.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATA, make_data, q, show, snowflake  # noqa: E402
from labs.lab_04_merge_qualify_scd2 import MERGE_ORDERS  # noqa: E402

MART = """
CREATE OR REPLACE TABLE marts.daily_city_revenue AS
SELECT event_ts_placed::DATE AS order_day, city,
       count_if(status = 'delivered') AS delivered_orders,
       count_if(status = 'cancelled') AS cancelled_orders,
       count_if(status = 'refunded')  AS refunded_orders,
       round(sum(IFF(status = 'delivered', amount, 0)), 2)::NUMBER(12,2) AS net_revenue
FROM (SELECT o.*, f.first_ts AS event_ts_placed FROM core.orders o
      JOIN (SELECT v:order_id::INT AS order_id, min(v:event_ts::TIMESTAMP_NTZ) AS first_ts
            FROM raw.order_events GROUP BY 1) f USING (order_id)) x
GROUP BY ALL
"""


def late_file() -> Path:
    """Day 8: a few refunds of old orders, 20 new orders, and 5 duplicated old events."""
    old = [json.loads(line) for line in open(DATA / "order_events.json")]
    delivered = sorted({e["order_id"] for e in old if e["status"] == "delivered"})[:6]
    by_id = {e["order_id"]: e for e in old if e["status"] == "placed"}
    out = [{**by_id[i], "status": "refunded", "event_ts": "2026-12-08T10:00:00"} for i in delivered]
    nxt = max(by_id) + 1
    for k in range(20):
        base = {**by_id[1 + k], "order_id": nxt + k}
        out.append({**base, "status": "placed", "event_ts": f"2026-12-08T12:{k:02d}:00"})
        out.append({**base, "status": "delivered", "event_ts": f"2026-12-08T13:{k:02d}:00"})
    out += old[:5]
    p = DATA / "order_events_2026-12-08.json"
    p.write_text("".join(json.dumps(e) + "\n" for e in out))
    return p


def python_truth(files: list[Path]) -> dict:
    latest = {}
    for f in files:
        for line in open(f):
            e = json.loads(line)
            if e["order_id"] not in latest or e["event_ts"] > latest[e["order_id"]]["event_ts"]:
                latest[e["order_id"]] = e
    rev = defaultdict(float)
    for e in latest.values():
        if e["status"] == "delivered":
            rev[e["restaurant"]["city"]] += sum(i["qty"] * i["price"] for i in e["items"])
    return {"orders": len(latest), "net_revenue": round(sum(rev.values()), 2)}


def build(cur) -> dict:
    q(cur, MERGE_ORDERS)
    q(cur, "CREATE SCHEMA IF NOT EXISTS marts")
    q(cur, MART)
    return {"orders": q(cur, "SELECT count(*) FROM core.orders")[0][0],
            "net_revenue": round(float(q(cur, "SELECT sum(net_revenue) FROM marts.daily_city_revenue")[0][0]), 2)}


def main() -> dict:
    make_data()
    late = late_file()
    with snowflake() as cur:
        q(cur, "CREATE OR REPLACE STAGE raw.landing")
        q(cur, "CREATE OR REPLACE TABLE raw.order_events (v VARIANT)")
        q(cur, """CREATE OR REPLACE TABLE core.orders (order_id INT, customer_id INT, restaurant_id INT, city STRING,
                  status STRING, event_ts TIMESTAMP_NTZ, amount NUMBER(12,2))""")
        q(cur, f"PUT file://{DATA}/order_events.json @raw.landing")
        q(cur, "COPY INTO raw.order_events FROM @raw.landing/order_events.json FILE_FORMAT = (TYPE = JSON)")
        b1 = build(cur)
        t1 = python_truth([DATA / "order_events.json"])
        print(f"batch 1: {b1['orders']} orders, net revenue {b1['net_revenue']:,.2f}  "
              f"(python {t1['orders']}, {t1['net_revenue']:,.2f})  match: {b1 == t1}")

        q(cur, f"PUT file://{late} @raw.landing")
        for f in ["order_events.json", late.name]:                      # COPY both: old one is skipped
            r = q(cur, f"COPY INTO raw.order_events FROM @raw.landing/{f} FILE_FORMAT = (TYPE = JSON)")
            print(f"COPY {f}: {r[0][1] if len(r[0]) > 1 else r[0][0]}")
        b2 = build(cur)
        t2 = python_truth([DATA / "order_events.json", late])
        print(f"batch 2: {b2['orders']} orders, net revenue {b2['net_revenue']:,.2f}  "
              f"(python {t2['orders']}, {t2['net_revenue']:,.2f})  match: {b2 == t2}")
        b3 = build(cur)
        print(f"rerun:   {b3['orders']} orders, net revenue {b3['net_revenue']:,.2f}  unchanged: {b3 == b2}")
        show(cur, """SELECT city, sum(delivered_orders)::INT AS delivered, sum(refunded_orders)::INT AS refunded,
                            sum(net_revenue)::NUMBER(12,2) AS net_revenue FROM marts.daily_city_revenue GROUP BY 1 ORDER BY 1""",
             "marts.daily_city_revenue, all days")
        return {"batch1": b1, "truth1": t1, "batch2": b2, "truth2": t2, "rerun_same": b3 == b2}


if __name__ == "__main__":
    main()
