"""Code-checked answers for exercises 1-6 (see ../../15-solutions.md). Snowflake SQL on fakesnow, checked in Python."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common import DATA, make_data, q, show, snowflake  # noqa: E402
from labs import lab_07_cost, lab_08_rbac_policies  # noqa: E402
from labs.lab_02_loading import load  # noqa: E402

OK: list[bool] = []


def check(n: int, title: str, ok: bool) -> None:
    OK.append(ok)
    print(f"=== Exercise {n}: {title}  [{'OK' if ok else 'MISMATCH'}]\n")


make_data()
EV = [json.loads(line) for line in open(DATA / "order_events.json")]
PLACED = {}
for e in EV:
    if e["status"] == "placed":
        PLACED.setdefault(e["order_id"], e)

with snowflake() as cur:
    load(cur)
    # 1. top 2 SKUs by units per restaurant city
    rows = show(cur, """
        WITH lines AS (
          SELECT v:order_id::INT order_id, v:restaurant.city::STRING city, i.value:sku::STRING sku, i.value:qty::INT qty
          FROM raw.order_events, LATERAL FLATTEN(input => v:items) i
          WHERE v:status::STRING = 'placed'
          QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id, i.index ORDER BY v:event_ts) = 1)
        SELECT city, sku, sum(qty)::INT AS units FROM lines GROUP BY city, sku
        QUALIFY RANK() OVER (PARTITION BY city ORDER BY sum(qty) DESC, sku) <= 2
        ORDER BY city, units DESC, sku""", "1) top 2 SKUs by units in each city")
    units = defaultdict(Counter)
    for e in PLACED.values():
        for i in e["items"]:
            units[e["restaurant"]["city"]][i["sku"]] += i["qty"]
    py = sorted((c, s, u) for c, cnt in units.items() for s, u in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:2])
    check(1, "top SKUs per city", sorted((r[0], r[1], int(r[2])) for r in rows) == py)

    # 2. refunds: hours from delivery to refund, using LAG over each order's events
    rows = show(cur, """
        WITH ev AS (SELECT DISTINCT v:order_id::INT order_id, v:status::STRING status, v:event_ts::TIMESTAMP_NTZ ts
                    FROM raw.order_events),
        seq AS (SELECT *, LAG(status) OVER (PARTITION BY order_id ORDER BY ts) prev_status,
                          LAG(ts) OVER (PARTITION BY order_id ORDER BY ts) prev_ts FROM ev)
        SELECT count(*) AS refunds, round(avg(DATEDIFF(minute, prev_ts, ts)) / 60, 1) AS avg_hours_after_delivery
        FROM seq WHERE status = 'refunded' AND prev_status = 'delivered'""", "2) refunds after delivery")
    refunded = {e["order_id"] for e in EV if e["status"] == "refunded"}
    check(2, "refund count matches", int(rows[0][0]) == len(refunded))

    # 3. exact duplicate events
    rows = q(cur, """SELECT count(*) FROM (SELECT v FROM raw.order_events
                     QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id, v:status, v:event_ts ORDER BY 1) > 1)""")
    dupes = len(EV) - len({(e["order_id"], e["status"], e["event_ts"]) for e in EV})
    print(f"-- 3) exact duplicate events: snowflake {rows[0][0]}, python {dupes}")
    check(3, "duplicates found by QUALIFY", int(rows[0][0]) == dupes)

    # 4. rebuild nested JSON from flat lines: ARRAY_AGG + OBJECT_CONSTRUCT (the reverse of FLATTEN)
    q(cur, """CREATE OR REPLACE TABLE core.lines AS
              SELECT v:order_id::INT order_id, i.index line_no, i.value:sku::STRING sku, i.value:qty::INT qty
              FROM raw.order_events, LATERAL FLATTEN(input => v:items) i WHERE v:status::STRING = 'placed'
              QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id, i.index ORDER BY v:event_ts) = 1""")
    rows = q(cur, """SELECT order_id, ARRAY_AGG(OBJECT_CONSTRUCT('sku', sku, 'qty', qty)) WITHIN GROUP (ORDER BY line_no)
                     FROM core.lines WHERE order_id = 1 GROUP BY 1""")
    rebuilt = json.loads(rows[0][1])
    print("-- 4) order 1 rebuilt:", rebuilt)
    check(4, "ARRAY_AGG/OBJECT_CONSTRUCT round-trips FLATTEN",
          rebuilt == [{"sku": i["sku"], "qty": i["qty"]} for i in PLACED[1]["items"]])

# 5. warehouse choice for 1,000 short BI queries (8 s on XS) spread over 10 hours
arr = [int(36000 * k / 1000) + 32400 for k in range(1000)]
res = {s: lab_07_cost.simulate(arr, 8, s, 60) for s in ["XS", "S", "M"]}
for s, r in res.items():
    print(f"-- 5) {s}: query {r['query_s']} s, {r['credits']} credits/day")
check(5, "XS is cheapest when queries are short and steady (warehouse never suspends)",
      min(res, key=lambda s: res[s]["credits"]) == "XS")

# 6. a new role: finance reads marts, nothing else; sees all rows, masked phones
lab_08_rbac_policies.GRANTS_ROLE_TO_ROLE["FINANCE"] = ["SYSADMIN"]
lab_08_rbac_policies.GRANTS_ROLE_TO_ROLE["ANALYST"].append("FINANCE")      # GRANT ROLE ANALYST TO ROLE FINANCE
lab_08_rbac_policies.USERS["asha"] = "FINANCE"
lab_08_rbac_policies.ROW_ACCESS["FINANCE"] = {"Bengaluru", "Chennai", "Hyderabad", "Pune"}
can = lab_08_rbac_policies.can
rows = lab_08_rbac_policies.select_orders("asha")
print("-- 6) asha (FINANCE):", [(r["city"], r["phone"]) for r in rows])
check(6, "finance can read marts but not raw", can("asha", "SELECT", "MARTS.ORDERS")
      and not can("asha", "INSERT", "RAW.ORDER_EVENTS") and len(rows) == 3 and all("*" in r["phone"] for r in rows))

print(f"Summary: {sum(OK)} of {len(OK)} exercises check out")
sys.exit(0 if all(OK) else 1)
