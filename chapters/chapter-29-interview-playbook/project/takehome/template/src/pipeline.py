"""FoodRun take-home pipeline: raw CSVs -> quarantine + daily_city_revenue (DuckDB).

Rerun-safe: both outputs are rebuilt inside one transaction from all input files.
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import duckdb

log = logging.getLogger("pipeline")

SQL = """
CREATE OR REPLACE TEMP TABLE raw AS
SELECT *, filename AS source_file
FROM read_csv('{input}/orders_*.csv', all_varchar = true, filename = true);

CREATE OR REPLACE TEMP TABLE typed AS
SELECT order_id, TRY_CAST(restaurant_id AS INTEGER) AS restaurant_id,
       TRY_CAST(amount AS DECIMAL(12, 2)) AS amount,
       TRY_CAST(order_ts AS TIMESTAMPTZ) AS order_ts,
       TRY_CAST(updated_at AS TIMESTAMPTZ) AS updated_at, source_file
FROM raw;

CREATE OR REPLACE TABLE quarantine AS
SELECT *, CASE WHEN order_ts IS NULL THEN 'bad_timestamp' ELSE 'bad_amount' END AS reason
FROM typed WHERE order_ts IS NULL OR amount IS NULL OR amount < 0;

CREATE OR REPLACE TEMP TABLE clean AS
SELECT * EXCLUDE (rn) FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, source_file DESC) AS rn
  FROM typed WHERE order_ts IS NOT NULL AND amount IS NOT NULL AND amount >= 0)
WHERE rn = 1;

CREATE OR REPLACE TABLE daily_city_revenue AS
SELECT CAST(timezone('Asia/Kolkata', c.order_ts) AS DATE) AS day,
       COALESCE(r.city, 'UNKNOWN') AS city,
       COUNT(*) AS orders, SUM(c.amount) AS revenue
FROM clean c LEFT JOIN read_json_auto('{input}/restaurants.json') r USING (restaurant_id)
GROUP BY 1, 2 ORDER BY 1, 2;
"""


def run(input_dir: Path, db: Path) -> dict[str, int]:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db))
    con.execute("BEGIN")
    con.execute(SQL.format(input=input_dir.as_posix()))
    stats = {
        "raw": con.execute("SELECT COUNT(*) FROM raw").fetchone()[0],
        "quarantined": con.execute("SELECT COUNT(*) FROM quarantine").fetchone()[0],
        "clean": con.execute("SELECT COUNT(*) FROM clean").fetchone()[0],
        "unknown_restaurant": con.execute(
            "SELECT COALESCE(SUM(orders), 0) FROM daily_city_revenue WHERE city = 'UNKNOWN'").fetchone()[0],
    }
    stats["duplicates_removed"] = stats["raw"] - stats["quarantined"] - stats["clean"]
    con.execute("COMMIT")
    for k, v in stats.items():
        log.info("%s=%s", k, v)
    print(con.execute("SELECT * FROM daily_city_revenue").df().to_string(index=False))
    print(con.execute("SELECT order_id, source_file, reason FROM quarantine ORDER BY order_id")
          .df().assign(source_file=lambda d: d.source_file.map(lambda p: Path(p).name)).to_string(index=False))
    con.close()
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=Path("sample_data"))
    ap.add_argument("--db", type=Path, default=Path("out/foodrun.duckdb"))
    a = ap.parse_args()
    run(a.input, a.db)
