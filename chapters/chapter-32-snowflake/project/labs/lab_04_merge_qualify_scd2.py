"""Lab 04: dedupe with QUALIFY, upsert with MERGE, and SCD type 2 with MERGE, Snowflake style.

The event log has duplicates and several statuses per order. We build:
  core.orders        current state per order (MERGE, newest event wins, rerun-safe)
  core.customers_scd2 history of customer cities (MERGE + INSERT, the two-step SCD2)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import q, show, snowflake  # noqa: E402
from labs.lab_02_loading import load  # noqa: E402

LATEST = """
SELECT v:order_id::INT AS order_id, v:customer.id::INT AS customer_id, v:restaurant.id::INT AS restaurant_id,
       v:restaurant.city::STRING AS city, v:status::STRING AS status, v:event_ts::TIMESTAMP_NTZ AS event_ts,
       (SELECT SUM(f.value:qty::INT * f.value:price::NUMBER(10,2)) FROM LATERAL FLATTEN(input => v:items) f) AS amount
FROM raw.order_events
QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id ORDER BY v:event_ts DESC) = 1
"""

MERGE_ORDERS = f"""
MERGE INTO core.orders t USING ({LATEST}) s ON t.order_id = s.order_id
WHEN MATCHED AND s.event_ts > t.event_ts THEN UPDATE SET status = s.status, event_ts = s.event_ts
WHEN NOT MATCHED THEN INSERT (order_id, customer_id, restaurant_id, city, status, event_ts, amount)
                      VALUES (s.order_id, s.customer_id, s.restaurant_id, s.city, s.status, s.event_ts, s.amount)
"""

SCD2_CLOSE = """
MERGE INTO core.customers_scd2 t USING raw.customers_changes s
ON t.customer_id = s.customer_id AND t.is_current
WHEN MATCHED AND t.city <> s.city THEN UPDATE SET is_current = FALSE, valid_to = s.changed_at
"""
SCD2_OPEN = """
INSERT INTO core.customers_scd2 (customer_id, city, valid_from, valid_to, is_current)
SELECT s.customer_id, s.city, s.changed_at, NULL, TRUE
FROM raw.customers_changes s
LEFT JOIN core.customers_scd2 t ON t.customer_id = s.customer_id AND t.is_current
WHERE t.customer_id IS NULL
"""


def main() -> dict:
    with snowflake() as cur:
        load(cur)
        show(cur, """SELECT count(*) AS events, count(DISTINCT v:order_id) AS orders,
                            count(*) - count(DISTINCT v:order_id || v:status::STRING || v:event_ts::STRING) AS exact_duplicates
                     FROM raw.order_events""", "the raw event log")
        q(cur, """CREATE OR REPLACE TABLE core.orders (order_id INT, customer_id INT, restaurant_id INT, city STRING,
                  status STRING, event_ts TIMESTAMP_NTZ, amount NUMBER(12,2))""")
        r1 = q(cur, MERGE_ORDERS)
        r2 = q(cur, MERGE_ORDERS)
        print(f"\nMERGE #1 (inserted, updated): {r1[0]}   MERGE #2, same input: {r2[0]}")
        status = show(cur, "SELECT status, count(*) AS orders, round(sum(amount), 2)::NUMBER(12,2) AS value FROM core.orders GROUP BY 1 ORDER BY 1",
                      "current state per order")

        # SCD2: initial load, then a batch where 3 customers moved and 1 is new
        q(cur, "CREATE OR REPLACE TABLE core.customers_scd2 (customer_id INT, city STRING, valid_from TIMESTAMP_NTZ, "
               "valid_to TIMESTAMP_NTZ, is_current BOOLEAN)")
        q(cur, "CREATE OR REPLACE TABLE raw.customers_changes AS SELECT customer_id, city, "
               "'2026-11-30 00:00:00'::TIMESTAMP_NTZ AS changed_at FROM raw.customers")
        q(cur, SCD2_CLOSE); q(cur, SCD2_OPEN)
        q(cur, """CREATE OR REPLACE TABLE raw.customers_changes (customer_id INT, city STRING, changed_at TIMESTAMP_NTZ)""")
        q(cur, """INSERT INTO raw.customers_changes
                  SELECT customer_id, IFF(city = 'Pune', 'Chennai', 'Pune'), '2026-12-04 10:00:00'::TIMESTAMP_NTZ
                  FROM raw.customers WHERE customer_id IN (1, 2, 3)
                  UNION ALL SELECT 301, 'Hyderabad', '2026-12-04 11:00:00'::TIMESTAMP_NTZ""")
        for _ in range(2):                       # run the batch twice: SCD2 must not double up
            q(cur, SCD2_CLOSE); q(cur, SCD2_OPEN)
        show(cur, """SELECT customer_id, city, valid_from, valid_to, is_current FROM core.customers_scd2
                     WHERE customer_id IN (1, 2, 3, 301) ORDER BY customer_id, valid_from""", "SCD2 after a batch, run twice")
        counts = q(cur, "SELECT count(*), count_if(is_current) FROM core.customers_scd2")[0]
        print(f"\nscd2 rows {counts[0]}, current rows {counts[1]} (301 customers, 3 moved)")
        return {"merge1": r1[0], "merge2": r2[0], "status": status, "scd2": counts}


if __name__ == "__main__":
    main()
