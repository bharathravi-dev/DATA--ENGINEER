"""DAX measures and the SQL that gives the same number (lesson 05).

Power BI isn't available on Linux or in CI, so this lab shows each DAX measure
next to an equivalent SQL query on the same star schema, evaluated for a
"filter context" (what a visual's row or slicer selects). Paste the DAX into
Power BI Desktop over this model to check: you should see these numbers.
DAX column: ⚠️ NOT RUN here (no Power BI). SQL column: run on DuckDB.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gold"))
from build_gold import connect  # noqa: E402

CTX = {"city": "Pune", "day": "2026-11-12"}   # the filter context of one visual cell

BASE = """FROM fct_orders f JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)"""

MEASURES = [
    ("Net Revenue",
     'Net Revenue = CALCULATE ( SUM ( fct_orders[amount] ), fct_orders[status] = "delivered" )',
     f"SELECT SUM(amount) {BASE} WHERE status = 'delivered' AND r.city = '{{city}}' AND d.date = '{{day}}'"),
    ("Delivered Orders",
     'Delivered Orders = CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[status] = "delivered" )',
     f"SELECT COUNT(*) {BASE} WHERE status = 'delivered' AND r.city = '{{city}}' AND d.date = '{{day}}'"),
    ("AOV",
     "AOV = DIVIDE ( [Net Revenue], [Delivered Orders] )   -- DIVIDE returns BLANK, not an error, on 0",
     f"SELECT SUM(amount) / NULLIF(COUNT(*), 0) {BASE} WHERE status = 'delivered' AND r.city = '{{city}}' AND d.date = '{{day}}'"),
    ("Net Revenue 7d (rolling)",
     "Net Revenue 7d = CALCULATE ( [Net Revenue], DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -7, DAY ) )",
     f"SELECT SUM(amount) {BASE} WHERE status = 'delivered' AND r.city = '{{city}}' "
     "AND d.date > DATE '{day}' - INTERVAL 7 DAY AND d.date <= DATE '{day}'"),
    ("Net Revenue MTD",
     "Net Revenue MTD = TOTALMTD ( [Net Revenue], dim_date[date] )",
     f"SELECT SUM(amount) {BASE} WHERE status = 'delivered' AND r.city = '{{city}}' "
     "AND d.date >= date_trunc('month', DATE '{day}') AND d.date <= DATE '{day}'"),
    ("Net Revenue same day last week",
     "Net Revenue LW = CALCULATE ( [Net Revenue], DATEADD ( dim_date[date], -7, DAY ) )",
     f"SELECT SUM(amount) {BASE} WHERE status = 'delivered' AND r.city = '{{city}}' AND d.date = DATE '{{day}}' - INTERVAL 7 DAY"),
    ("% of all cities (that day)",
     "City Share = DIVIDE ( [Net Revenue], CALCULATE ( [Net Revenue], ALL ( dim_restaurant[city] ) ) )",
     f"SELECT SUM(amount) FILTER (WHERE r.city = '{{city}}') / SUM(amount) {BASE} WHERE status = 'delivered' AND d.date = '{{day}}'"),
    ("Cuisine rank in city (all time)",
     "Cuisine Rank = RANKX ( ALL ( dim_restaurant[cuisine] ), [Net Revenue] )   -- evaluated per cuisine row",
     f"SELECT cuisine, RANK() OVER (ORDER BY SUM(amount) DESC) {BASE} WHERE status = 'delivered' "
     "AND r.city = '{city}' GROUP BY cuisine ORDER BY 2"),
]


def main() -> list[tuple[str, object]]:
    con = connect()
    out = []
    print(f"Filter context: city = {CTX['city']}, date = {CTX['day']}\n")
    for name, dax, sql in MEASURES:
        rows = con.execute(sql.format(**CTX)).fetchall()
        val = rows[0][0] if len(rows) == 1 and len(rows[0]) == 1 else rows
        if isinstance(val, float) or hasattr(val, "as_tuple"):
            val = round(float(val), 4)
        out.append((name, val))
        print(f"{name}\n  DAX: {dax}\n  SQL result: {val}\n")
    return out


if __name__ == "__main__":
    main()
