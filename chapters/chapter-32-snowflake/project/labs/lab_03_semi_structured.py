"""Lab 03: VARIANT, path access, casting, LATERAL FLATTEN, and building typed tables from JSON."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATA, q, show, snowflake  # noqa: E402
from labs.lab_02_loading import load  # noqa: E402

ITEMS_SQL = """
SELECT e.v:order_id::INT AS order_id, i.index AS line_no,
       i.value:sku::STRING AS sku, i.value:qty::INT AS qty, i.value:price::NUMBER(10,2) AS price
FROM raw.order_events e, LATERAL FLATTEN(input => e.v:items) i
WHERE e.v:status::STRING = 'placed'
QUALIFY ROW_NUMBER() OVER (PARTITION BY e.v:order_id, i.index ORDER BY e.v:event_ts) = 1
"""


def main() -> dict:
    with snowflake() as cur:
        load(cur)
        show(cur, """SELECT v:order_id::INT AS order_id, v:status::STRING AS status, v:customer.id::INT AS customer_id,
                            v:restaurant.city::STRING AS city, ARRAY_SIZE(v:items) AS n_items
                     FROM raw.order_events ORDER BY order_id, v:event_ts LIMIT 5""", "path access and casts")
        q(cur, f"CREATE OR REPLACE TABLE core.order_items AS {ITEMS_SQL}")
        show(cur, """SELECT count(DISTINCT order_id) AS orders, count(*) AS lines, sum(qty)::INT AS units,
                            round(sum(qty * price), 2) AS gross_value FROM core.order_items""",
             "FLATTEN: one row per order line")
        sf = q(cur, "SELECT round(sum(qty * price), 2) FROM core.order_items")[0][0]
    # independent check in plain Python
    seen, total = set(), 0.0
    for line in open(DATA / "order_events.json"):
        e = json.loads(line)
        if e["status"] == "placed" and e["order_id"] not in seen:
            seen.add(e["order_id"])
            total += sum(i["qty"] * i["price"] for i in e["items"])
    print(f"\npython check: gross value {total:,.2f}  matches: {abs(float(sf) - total) < 0.01}")
    return {"snowflake": float(sf), "python": round(total, 2)}


if __name__ == "__main__":
    main()
