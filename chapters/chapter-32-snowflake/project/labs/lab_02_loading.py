"""Lab 02: stage -> PUT -> COPY INTO, for JSON (into VARIANT) and CSV.

Shows the Snowflake loading path and one property you must know: COPY INTO
remembers which files it loaded (64 days of load metadata), so running the same
COPY twice doesn't load twice.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATA, make_data, q, show, snowflake  # noqa: E402


def load(cur) -> dict:
    q(cur, "CREATE OR REPLACE STAGE raw.landing")                       # internal named stage
    q(cur, f"PUT file://{DATA}/order_events.json @raw.landing")
    q(cur, f"PUT file://{DATA}/customers.csv @raw.landing")
    q(cur, "CREATE OR REPLACE TABLE raw.order_events (v VARIANT)")
    q(cur, """CREATE OR REPLACE TABLE raw.customers (customer_id INT, name STRING, city STRING, signup_date DATE)""")
    r1 = q(cur, "COPY INTO raw.order_events FROM @raw.landing/order_events.json FILE_FORMAT = (TYPE = JSON)")
    r2 = q(cur, "COPY INTO raw.customers FROM @raw.landing/customers.csv FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1)")
    return {"events_copy": r1, "customers_copy": r2}


def main() -> None:
    make_data()
    with snowflake() as cur:
        res = load(cur)
        show(cur, "LIST @raw.landing", "files in the stage (PUT gzips them)")
        print("\n-- COPY INTO results (file, status, rows_parsed, rows_loaded, ...)")
        print("  ", res["events_copy"][0][:4])
        print("  ", res["customers_copy"][0][:4])
        again = q(cur, "COPY INTO raw.order_events FROM @raw.landing/order_events.json FILE_FORMAT = (TYPE = JSON)")
        print("\n-- the same COPY again:", again[0][0])
        show(cur, "SELECT count(*) AS event_rows FROM raw.order_events", "rows after two COPY commands")
        show(cur, "SELECT count(*) AS customers FROM raw.customers")


if __name__ == "__main__":
    main()
