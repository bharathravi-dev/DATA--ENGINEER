"""Lab 09: Snowpark for Python, run with Snowpark's local testing mode (no account needed).

The same DataFrame code runs inside Snowflake when you create the session with real
connection parameters: operations are pushed down as SQL to a warehouse; nothing is
pulled to your laptop until collect()/to_pandas().
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATA, make_data  # noqa: E402


def session():
    from snowflake.snowpark import Session
    return Session.builder.config("local_testing", True).create()


def main() -> list:
    from snowflake.snowpark import Window
    from snowflake.snowpark.functions import col, count, row_number, sum as sum_

    make_data()
    rows = []
    for line in open(DATA / "order_events.json"):
        e = json.loads(line)
        amount = round(sum(i["qty"] * i["price"] for i in e["items"]), 2)
        rows.append([e["order_id"], e["restaurant"]["city"], e["status"], e["event_ts"], amount])
    s = session()
    ev = s.create_dataframe(rows, schema=["ORDER_ID", "CITY", "STATUS", "EVENT_TS", "AMOUNT"])
    latest = (ev.with_column("RN", row_number().over(Window.partition_by("ORDER_ID").order_by(col("EVENT_TS").desc())))
                .filter(col("RN") == 1).drop("RN"))
    latest.write.save_as_table("ORDERS_CURRENT", mode="overwrite")
    by_city = (s.table("ORDERS_CURRENT").filter(col("STATUS") == "delivered")
                .group_by("CITY").agg(count("ORDER_ID").alias("ORDERS"), sum_("AMOUNT").alias("NET_REVENUE"))
                .sort("CITY"))
    out = by_city.collect()
    print("delivered orders and net revenue by restaurant city (Snowpark, local testing):")
    for r in out:
        print(f"  {r['CITY']:10} {r['ORDERS']:4}  {float(r['NET_REVENUE']):12,.2f}")
    s.close()
    return [(r["CITY"], r["ORDERS"], round(float(r["NET_REVENUE"]), 2)) for r in out]


if __name__ == "__main__":
    main()
