"""Lab 07: migrating from on-prem Hadoop/Hive to the cloud. The legacy table (Hive-style partitions, string dates,
'' for null, local-time timestamps) is copied and converted; during the parallel run a reconciliation job compares
old and new per partition (counts, sums, order-independent row hashes) and finds the three bugs the migration
introduced before anyone switches a dashboard over."""
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from common import CITIES, WORK, title  # noqa: E402

BASE = WORK / "lab07"
shutil.rmtree(BASE, ignore_errors=True)
rnd = random.Random(7)
con = duckdb.connect()

title("1. the legacy Hive table: orders partitioned by dt=YYYYMMDD, strings everywhere")
rows = []
for d in range(1, 11):
    for i in range(5_000):
        rows.append({"order_id": f"{d:02d}{i:05d}", "city": rnd.choice(CITIES + [""]),            # '' means unknown
                     "amount": f"{rnd.uniform(100, 2000):.2f}", "ordered_at_ist": f"2026-03-{d:02d} {rnd.randint(0, 23):02d}:{rnd.randint(0, 59):02d}:00",
                     "dt": f"202603{d:02d}"})
legacy = pd.DataFrame(rows)
for dt, g in legacy.groupby("dt"):
    (BASE / "hive" / f"dt={dt}").mkdir(parents=True)
    g.drop(columns="dt").to_parquet(BASE / "hive" / f"dt={dt}" / "000000_0.parquet", index=False)
print(f"  {len(legacy):,} rows in {legacy.dt.nunique()} partitions; amount is a string, '' means null, timestamps are IST")

title("2. the migration job (with three realistic bugs)")
hive = f"read_parquet('{BASE}/hive/*/*.parquet', hive_partitioning = true)"
con.execute(f"""CREATE TABLE cloud_orders AS
  SELECT CAST(order_id AS BIGINT) AS order_id,
         city,                                                                   -- bug 1: '' kept instead of NULL
         CAST(amount AS DECIMAL(12, 2)) AS amount,
         CAST(ordered_at_ist AS TIMESTAMP) - INTERVAL 5 HOURS AS ordered_at_utc,  -- bug 2: IST is UTC+5:30, not +5
         strptime(CAST(dt AS VARCHAR), '%Y%m%d')::DATE AS order_date
  FROM {hive}
  WHERE NOT (dt = 20260307 AND order_id LIKE '%7')                               -- bug 3: a failed copy task lost files""")
print("  copied with a type-converting CTAS; the cloud table is what the new pipelines will read")

title("3. reconciliation, level 1: row counts per partition")
cnt = con.execute(f"""SELECT h.dt, h.n AS hive_rows, c.n AS cloud_rows FROM
    (SELECT CAST(dt AS VARCHAR) AS dt, count(*) n FROM {hive} GROUP BY 1) h
    LEFT JOIN (SELECT strftime(order_date, '%Y%m%d') dt, count(*) n FROM cloud_orders GROUP BY 1) c USING (dt)
    WHERE h.n IS DISTINCT FROM c.n ORDER BY 1""").fetchall()
print(f"  partitions with different counts: {cnt}")

title("4. level 2: column sums and null counts per partition")
agg = con.execute(f"""SELECT h.dt, h.amt, c.amt, h.nulls, c.nulls FROM
    (SELECT CAST(dt AS VARCHAR) dt, round(sum(CAST(amount AS DOUBLE)), 2) amt, count(*) FILTER (WHERE city = '') nulls FROM {hive} GROUP BY 1) h
    JOIN (SELECT strftime(order_date, '%Y%m%d') dt, round(sum(amount)::DOUBLE, 2) amt, count(*) FILTER (WHERE city IS NULL) nulls
          FROM cloud_orders GROUP BY 1) c USING (dt)
    WHERE h.amt <> c.amt OR h.nulls <> c.nulls ORDER BY 1 LIMIT 3""").fetchall()
print(f"  first partitions with different sums or null counts (dt, hive sum, cloud sum, hive nulls, cloud nulls): {agg}")

title("5. level 3: order-independent row hashes (catches value changes that keep counts and sums)")
hh = con.execute(f"""SELECT CAST(dt AS VARCHAR), bit_xor(hash(CAST(order_id AS BIGINT), nullif(city, ''),
                       CAST(ordered_at_ist AS TIMESTAMP) - INTERVAL '5 hours 30 minutes')) FROM {hive} GROUP BY 1""").fetchall()
ch = dict(con.execute("""SELECT strftime(order_date, '%Y%m%d'), bit_xor(hash(order_id, city, ordered_at_utc))
                         FROM cloud_orders GROUP BY 1""").fetchall())
bad = [dt for dt, h in sorted(hh) if ch.get(dt) != h]
print(f"  partitions whose row-hash differs (expected values computed with the correct rules): {len(bad)} of {len(hh)}")
sample = con.execute(f"""SELECT h.order_id, h.ordered_at_ist, c.ordered_at_utc FROM {hive} h JOIN cloud_orders c
                         ON CAST(h.order_id AS BIGINT) = c.order_id LIMIT 1""").fetchone()
print(f"  sample diff: order {sample[0]} at {sample[1]} IST became {sample[2]} UTC (should be 30 minutes earlier)")

title("6. fix, re-copy, re-reconcile")
con.execute(f"""CREATE OR REPLACE TABLE cloud_orders AS
  SELECT CAST(order_id AS BIGINT) AS order_id, nullif(city, '') AS city, CAST(amount AS DECIMAL(12, 2)) AS amount,
         CAST(ordered_at_ist AS TIMESTAMP) - INTERVAL '5 hours 30 minutes' AS ordered_at_utc,
         strptime(CAST(dt AS VARCHAR), '%Y%m%d')::DATE AS order_date FROM {hive}""")
ch = dict(con.execute("""SELECT strftime(order_date, '%Y%m%d'), bit_xor(hash(order_id, city, ordered_at_utc))
                         FROM cloud_orders GROUP BY 1""").fetchall())
bad = [dt for dt, h in sorted(hh) if ch.get(dt) != h]
print(f"  partitions that still differ: {len(bad)}")
assert not bad
print("  Only now do consumers move, one at a time (strangler pattern), with the old system kept read-only as fallback.")
print("  Reconcile at three levels: counts (cheap, catches lost files), sums/nulls (catches type and null bugs),")
print("  row hashes (catches value changes). Run it daily during the parallel run, not once.")
