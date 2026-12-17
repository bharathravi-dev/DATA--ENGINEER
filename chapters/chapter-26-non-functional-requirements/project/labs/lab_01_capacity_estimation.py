"""Lab 01 (lesson 01): capacity estimation with MEASURED inputs, from 1,000 to 10 million orders a day.

1. Measure bytes per event and the compression ratio by writing real FoodRun events as JSON and Parquet.
2. Project storage per day / per year for every stream (orders, rider GPS pings, app clicks) at four scales,
   including Kafka replicas and retention, and Delta time-travel overhead.
3. Throughput: average and peak events per second; Kafka partitions with headroom.
4. Latency and freshness: a freshness budget broken down by pipeline stage.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyarrow as pa
import pyarrow.parquet as pq
from common import SECONDS_PER_DAY, WORK, human_bytes, order_events, title

title("1. Measure, don't guess: bytes per event and compression")
ev = order_events(20_000, seed=1, days=1)
for e in ev:
    e["event_time"] = e["event_time"].isoformat()
    e["ingest_time"] = e["ingest_time"].isoformat()
d = WORK / "lab01"
shutil.rmtree(d, ignore_errors=True)
d.mkdir(parents=True)
json_path = d / "orders.jsonl"
json_path.write_text("\n".join(json.dumps(e) for e in ev))
tbl = pa.Table.from_pylist(ev)
sizes = {"json": json_path.stat().st_size}
for codec in ["snappy", "zstd"]:
    p = d / f"orders_{codec}.parquet"
    pq.write_table(tbl, p, compression=codec)
    sizes[codec] = p.stat().st_size
n = len(ev)
bpe_json = sizes["json"] / n
print(f"  {n:,} order events")
for k, v in sizes.items():
    print(f"  {k:<7} {human_bytes(v):>10}  {v / n:6.1f} B/event  ratio vs JSON {sizes['json'] / v:4.1f}x")
ratio = sizes["json"] / sizes["zstd"]
print("  Measured on our own data. Use these numbers in the estimate below, not a blog post's.")

title("2. Storage at four scales")
# Per delivered order the platform sees ~2 order events, plus rider GPS pings and app clicks.
# ⚠️ Assumptions (write them down, then check them against production):
ASSUME = dict(
    order_events_per_order=2.0,
    rider_ping_bytes=180, pings_per_order=40,        # ping every 15 s over a ~10 min active delivery leg
    click_bytes=350, clicks_per_order=25,            # browsing sessions per order placed
    kafka_replicas=3, kafka_retention_days=7,
    lake_years=3, time_travel_overhead=0.15,         # old file versions kept for 7-30 days
)
SCALES = [1_000, 100_000, 1_000_000, 10_000_000]
print(f"  {'orders/day':>12} {'raw/day':>11} {'lake/day':>11} {'lake 3 yr':>11} {'kafka disk':>11}")
for orders in SCALES:
    streams = {
        "orders": orders * ASSUME["order_events_per_order"] * bpe_json,
        "pings": orders * ASSUME["pings_per_order"] * ASSUME["rider_ping_bytes"],
        "clicks": orders * ASSUME["clicks_per_order"] * ASSUME["click_bytes"],
    }
    raw = sum(streams.values())
    lake_day = raw / ratio * (1 + ASSUME["time_travel_overhead"])
    lake_3y = lake_day * 365 * ASSUME["lake_years"]
    kafka = raw * ASSUME["kafka_replicas"] * ASSUME["kafka_retention_days"]
    print(f"  {orders:>12,} {human_bytes(raw):>11} {human_bytes(lake_day):>11} {human_bytes(lake_3y):>11} "
          f"{human_bytes(kafka):>11}")
share = {k: v / raw for k, v in streams.items()}
print(f"  At every scale the mix is the same: orders {share['orders']:.0%}, pings {share['pings']:.0%}, "
      f"clicks {share['clicks']:.0%}.")
print("  The 'orders' table everyone talks about is the smallest stream. Size the big ones first.")

title("3. Throughput: events per second and Kafka partitions")
PEAK = 4.0                     # dinner peak / daily average, measured from the hourly profile below
PARTITION_MBPS = 5.0           # ⚠️ safe write throughput per partition we plan with (measure in Ch 13 lab)
CONSUMER_EPS = 2_000           # ⚠️ events/s ONE consumer instance handles (parse + enrich + write)
print(f"  {'orders/day':>12} {'avg ev/s':>10} {'peak ev/s':>10} {'peak MB/s':>10} {'by bytes':>9} {'by consumers':>13}"
      f" {'plan':>5}")
for orders in SCALES:
    evs = orders * (ASSUME["order_events_per_order"] + ASSUME["pings_per_order"] + ASSUME["clicks_per_order"])
    raw = orders * (ASSUME["order_events_per_order"] * bpe_json + ASSUME["pings_per_order"] *
                    ASSUME["rider_ping_bytes"] + ASSUME["clicks_per_order"] * ASSUME["click_bytes"])
    avg, peak = evs / SECONDS_PER_DAY, evs / SECONDS_PER_DAY * PEAK
    peak_mb = raw / SECONDS_PER_DAY * PEAK / 1e6
    by_bytes = max(3, int(-(-peak_mb * 2 // PARTITION_MBPS)))         # 2x headroom, round up, min 3
    by_cons = max(3, int(-(-peak * 2 // CONSUMER_EPS)))               # one consumer per partition at most
    print(f"  {orders:>12,} {avg:>10,.0f} {peak:>10,.0f} {peak_mb:>10.2f} {by_bytes:>9} {by_cons:>13}"
          f" {max(by_bytes, by_cons):>5}")
print("  Bytes rarely decide partition count; consumer parallelism does. A group can't have more busy")
print("  consumers than partitions, and adding partitions later reshuffles keys (Ch 13 lesson 07).")

hourly = [0] * 24
for e in order_events(50_000, seed=2, days=1):
    hourly[e["event_time"].hour] += 1
print(f"  this generator's hourly profile is flat (max/avg {max(hourly) / (sum(hourly) / 24):.2f}): real food")
print("  delivery is not, so PEAK=4 is an assumption to replace with production's hourly counts.")

title("4. Freshness budget for the city-ops dashboard (target: 5 minutes, p95)")
budget = [("app -> Kafka (mobile network, batching)", 15), ("Kafka -> stream job trigger (30 s)", 30),
          ("stream job processing", 20), ("Delta commit + small-file overhead", 10),
          ("dashboard cache refresh (60 s)", 60), ("safety margin for late peaks", 165)]
total = 0
for stage, s in budget:
    total += s
    print(f"  {stage:<44} {s:>4} s   cumulative {total:>4} s")
assert total <= 300
print("  If any stage needs more, another must give it up, or the target moves. Write it in the design doc.")
