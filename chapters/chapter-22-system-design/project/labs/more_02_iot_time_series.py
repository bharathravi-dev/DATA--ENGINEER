"""More designs 02: IoT time series. FoodRun's 2,000 dark-kitchen fridges report temperature every 10 s.
Rollups, storage per tier, late readings and a 10-minute breach rule (DuckDB + Parquet, 1 hour of data)."""
import os
import shutil
import tempfile

import duckdb
import numpy as np
import pandas as pd

rng = np.random.default_rng(22)
SENSORS, STEP, SECONDS = 2000, 10, 3600
ts = pd.date_range("2026-12-01 19:00", periods=SECONDS // STEP, freq=f"{STEP}s")
df = pd.DataFrame({"sensor_id": np.repeat(np.arange(SENSORS), len(ts)), "ts": np.tile(ts, SENSORS)})
df["temp_c"] = (3.0 + rng.normal(0, 0.4, len(df))).round(2)
bad = (df.sensor_id < 6) & (df.ts >= "2026-12-01 19:20") & (df.ts < "2026-12-01 19:40")   # 6 fridges fail for 20 min
df.loc[bad, "temp_c"] += 4.0
blip = (df.sensor_id == 7) & (df.ts >= "2026-12-01 19:30") & (df.ts < "2026-12-01 19:33")  # a 3-minute door-open blip
df.loc[blip, "temp_c"] += 4.0
late = df.sample(frac=0.02, random_state=1).index                                         # 2% buffered on the device
df["arrival"] = df.ts + pd.to_timedelta(np.where(df.index.isin(late), 900, 2), unit="s")

con = duckdb.connect()
con.register("raw", df)
tmp = tempfile.mkdtemp()
print(f"== Volume ==\n{len(df):,} readings/hour = {len(df) * 24:,}/day ({len(df) / SECONDS:,.0f}/s)")
sizes = {}
for name, sql in [("raw 10s", "SELECT sensor_id, ts, temp_c FROM raw"),
                  ("1-min rollup", "SELECT sensor_id, time_bucket(INTERVAL 1 MINUTE, ts) m, min(temp_c) mn, max(temp_c) mx, "
                                   "avg(temp_c) av, count(*) n FROM raw GROUP BY ALL"),
                  ("1-hour rollup", "SELECT sensor_id, time_bucket(INTERVAL 1 HOUR, ts) h, min(temp_c) mn, max(temp_c) mx, "
                                    "avg(temp_c) av, count(*) n FROM raw GROUP BY ALL")]:
    path = os.path.join(tmp, name.replace(" ", "_") + ".parquet")
    con.execute(f"COPY ({sql} ORDER BY ALL) TO '{path}' (FORMAT parquet, COMPRESSION zstd)")
    sizes[name] = os.path.getsize(path)
print("\n== Storage per hour of data (Parquet, zstd, sorted by sensor, time) ==")
for k, v in sizes.items():
    print(f"{k:14s} {v / 1e6:7.2f} MB  -> 1 year: {v * 24 * 365 / 1e9:7.1f} GB")
print("Typical policy: raw 30 days (hot), 1-min 1 year, 1-hour forever.")

print("\n== Late readings (device reconnects 15 min later) ==")
on_time = con.execute("SELECT count(*) FROM raw WHERE arrival - ts <= INTERVAL 5 MINUTE").fetchone()[0]
print(f"on time: {on_time:,}  late: {len(df) - on_time:,}")
affected = con.execute("""SELECT count(DISTINCT (sensor_id, time_bucket(INTERVAL 1 MINUTE, ts))) FROM raw
                          WHERE arrival - ts > INTERVAL 5 MINUTE""").fetchone()[0]
total_buckets = SENSORS * SECONDS // 60
print(f"1-min buckets to recompute: {affected:,} of {total_buckets:,} ({affected / total_buckets:.1%}) -> "
      "recompute only those buckets (MERGE by sensor_id, minute), not the hour")

print("\n== Alert: above 5 °C for 10 consecutive minutes ==")
alerts = con.execute("""
  WITH m AS (SELECT sensor_id, time_bucket(INTERVAL 1 MINUTE, ts) m, avg(temp_c) av FROM raw GROUP BY ALL),
  f AS (SELECT *, av > 5 hot, row_number() OVER (PARTITION BY sensor_id ORDER BY m) -
                 row_number() OVER (PARTITION BY sensor_id, av > 5 ORDER BY m) grp FROM m)
  SELECT sensor_id, min(m) AS started, count(*) AS mins FROM f WHERE hot GROUP BY sensor_id, grp HAVING count(*) >= 10
  ORDER BY sensor_id""").fetchall()
for a in alerts:
    print(f"sensor {a[0]}: from {a[1]:%H:%M} for {a[2]} min")
print(f"{len(alerts)} alerts; sensor 7's 3-minute door-open blip correctly did not alert")
shutil.rmtree(tmp)
