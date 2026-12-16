"""Code-checked answers for exercises 1, 2, 4, 5 and 9 (see ../../16-solutions.md).

Each answer is computed in the warehouse (SQL) and checked another way
(pandas on the silver snapshots, Postgres, or Kafka itself).
Needs the stack up and ./run_demo.sh 7 done.  Run: python solutions/solutions.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402
import psycopg  # noqa: E402

from pipeline.common import KAFKA, PG_DSN  # noqa: E402

WH = duckdb.connect(str(ROOT / "warehouse" / "foodrun.duckdb"), read_only=True)
EXP = ROOT / "warehouse" / "exports"
RESULTS: list[tuple[int, bool]] = []


def snap(name: str) -> pd.DataFrame:
    return pd.read_parquet(next((EXP / name).glob("*.parquet")))


def show(n: int, title: str, ok: bool, out) -> None:
    RESULTS.append((n, ok))
    print(f"\n=== Exercise {n}: {title}  [{'OK' if ok else 'MISMATCH'}]")
    print(out.to_string(index=False) if isinstance(out, pd.DataFrame) else out)


# 1. Revenue by city at order time vs current city
at_order = WH.execute("""
    SELECT f.customer_city_at_order AS city,
           round(sum(f.net_revenue), 2) AS revenue_city_at_order
    FROM marts.fct_orders f WHERE order_date BETWEEN '2026-12-01' AND '2026-12-07' GROUP BY 1""").df()
current = WH.execute("""
    SELECT c.city, round(sum(f.net_revenue), 2) AS revenue_current_city
    FROM marts.fct_orders f JOIN marts.dim_customer c ON c.customer_id = f.customer_id AND c.is_current
    WHERE order_date BETWEEN '2026-12-01' AND '2026-12-07' GROUP BY 1""").df()
moved = WH.execute("""
    SELECT count(*) FROM marts.fct_orders f JOIN marts.dim_customer c ON c.customer_id = f.customer_id AND c.is_current
    WHERE order_date BETWEEN '2026-12-01' AND '2026-12-07' AND c.city <> f.customer_city_at_order""").fetchone()[0]
# pandas: point-in-time lookup done by hand on the silver snapshots
o, cu = snap("orders"), snap("customers_scd2")
o = o[(o.order_date >= pd.Timestamp("2026-12-01").date()) & (o.order_date <= pd.Timestamp("2026-12-07").date())]
cu["valid_to"] = cu.valid_to.fillna(pd.Timestamp("2262-01-01"))
m = o.merge(cu, on="customer_id", suffixes=("", "_c"))
m = m[(m.placed_at >= m.valid_from) & (m.placed_at < m.valid_to)]
pd_rev = m.assign(net=m.amount.astype(float).where(m.status == "delivered", 0)).groupby("city").net.sum().round(2)
t1 = at_order.merge(current, on="city").sort_values("city")
ok1 = len(m) == len(o) and (t1.set_index("city").revenue_city_at_order.astype(float) - pd_rev).abs().max() < 0.01
show(1, "Revenue by city at order time vs current city", ok1,
     t1.to_string(index=False) + f"\norders whose customer has since moved city: {moved}")

# 2. Late refunds per order day (refund happened after the order's business day)
late_wh = WH.execute("""
    SELECT order_date, count(*) AS refunded_later FROM staging.stg_orders
    WHERE status = 'refunded' AND CAST(timezone('Asia/Kolkata', updated_at) AS DATE) > order_date
      AND order_date BETWEEN '2026-12-01' AND '2026-12-07'
    GROUP BY 1 ORDER BY 1""").df()
with psycopg.connect(PG_DSN) as con:
    late_pg = pd.DataFrame(con.execute("""
        SELECT (placed_at AT TIME ZONE 'Asia/Kolkata')::date AS order_date, count(*) AS refunded_later
        FROM orders WHERE status = 'refunded'
          AND (updated_at AT TIME ZONE 'Asia/Kolkata')::date > (placed_at AT TIME ZONE 'Asia/Kolkata')::date
          AND (placed_at AT TIME ZONE 'Asia/Kolkata')::date BETWEEN '2026-12-01' AND '2026-12-07'
        GROUP BY 1 ORDER BY 1""").fetchall(), columns=["order_date", "refunded_later"])
ok2 = late_wh.astype(str).values.tolist() == late_pg.astype(str).values.tolist()
show(2, "Orders refunded after their order day (late-arriving changes)", ok2, late_wh)

# 4. Funnel conversion by platform from raw events vs the aggregate
from_events = WH.execute("""
    WITH s AS (SELECT platform, session_id, max(event_name = 'order_placed')::int AS ordered
               FROM marts.fct_events GROUP BY ALL)
    SELECT platform, count(*) AS sessions, sum(ordered) AS ordered, round(sum(ordered) / count(*), 4) AS conversion
    FROM s GROUP BY 1 ORDER BY 1""").df()
from_agg = WH.execute("""SELECT platform, sum(sessions) AS sessions, sum(ordered) AS ordered
                         FROM marts.agg_funnel_daily GROUP BY 1 ORDER BY 1""").df()
cols = ["sessions", "ordered"]
ok4 = from_events[cols].astype(int).values.tolist() == from_agg[cols].astype(int).values.tolist()
show(4, "Conversion by platform from fct_events equals agg_funnel_daily", ok4, from_events)

# 5. Low-rated restaurants with enough ratings
low = WH.execute("""
    SELECT r.restaurant_id, r.restaurant_name, r.cuisine, count(*) AS ratings, round(avg(f.stars), 2) AS avg_stars
    FROM marts.fct_orders f JOIN marts.dim_restaurant r USING (restaurant_id)
    WHERE f.stars IS NOT NULL GROUP BY ALL HAVING count(*) >= 10 AND avg(f.stars) < 3.8 ORDER BY avg_stars""").df()
rt = snap("ratings")
g = rt.groupby("restaurant_id").stars.agg(["count", "mean"])
pd_low = sorted(g[(g["count"] >= 10) & (g["mean"] < 3.8)].index.tolist())
show(5, "Restaurants with >= 10 ratings and average < 3.8", sorted(low.restaurant_id.tolist()) == pd_low, low)

# 9. Kafka consumer lag of the bronze stream
from confluent_kafka import Consumer, TopicPartition  # noqa: E402

off_dir = ROOT / "lake" / "_checkpoints" / "bronze_kafka_raw" / "offsets"
latest = max((p for p in off_dir.iterdir() if p.name.isdigit()), key=lambda p: int(p.name))
committed = json.loads(latest.read_text().splitlines()[-1])        # {"topic": {"0": next_offset, ...}}
c = Consumer({"bootstrap.servers": KAFKA, "group.id": "lag-check", "enable.auto.commit": False})
rows = []
for topic, parts in sorted(committed.items()):
    for p, off in sorted(parts.items(), key=lambda kv: int(kv[0])):
        _, high = c.get_watermark_offsets(TopicPartition(topic, int(p)), timeout=10)
        rows.append({"topic": topic, "partition": int(p), "checkpoint": off, "end": high, "lag": high - off})
c.close()
lag = pd.DataFrame(rows)
show(9, "Bronze consumer lag per partition (0 after a run)", int(lag.lag.sum()) == 0,
     lag.groupby("topic")[["checkpoint", "end", "lag"]].sum().reset_index())

print(f"\nSummary: {sum(ok for _, ok in RESULTS)} of {len(RESULTS)} exercises check out")
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)
