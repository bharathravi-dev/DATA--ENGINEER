"""More designs 05: a logging/observability platform. Measure compression on real-looking logs,
then size and cost hot/warm/cold tiers. Prices are illustrative assumptions, not quotes."""
import gzip
import io
import json
import random

import pyarrow as pa
import pyarrow.parquet as pq

rnd = random.Random(22)
services = ["order-api", "payment-svc", "rider-app-gw", "menu-svc", "search-svc", "notif-svc"]
levels = ["DEBUG"] * 60 + ["INFO"] * 33 + ["WARN"] * 5 + ["ERROR"] * 2
rows = []
for i in range(200_000):
    lvl = rnd.choice(levels)
    rows.append({"ts": f"2026-12-01T19:{i // 4000 % 60:02d}:{i % 60:02d}.{i % 1000:03d}Z", "service": rnd.choice(services),
                 "level": lvl, "trace_id": f"{rnd.getrandbits(64):016x}", "city": rnd.choice(["BLR", "BOM", "DEL", "PNQ"]),
                 "msg": rnd.choice(["order placed", "payment authorised", "rider assigned", "menu cache miss",
                                    "search latency high", "push sent"]) + f" id={rnd.randint(1, 10**7)}",
                 "latency_ms": rnd.randint(2, 900)})
raw = "\n".join(json.dumps(r) for r in rows).encode()
gz = len(gzip.compress(raw, 6))
buf = io.BytesIO()
pq.write_table(pa.Table.from_pylist(rows), buf, compression="zstd")
pqz = buf.tell()
avg = len(raw) / len(rows)
print(f"== Measured on {len(rows):,} lines ==\navg JSON line {avg:.0f} B; gzip ratio {len(raw) / gz:.1f}x; "
      f"Parquet+zstd ratio {len(raw) / pqz:.1f}x")

# sizing: 120 services x 400 lines/s average
lines_s = 120 * 400
gb_day = lines_s * 86400 * avg / 1e9
debug_share = sum(r["level"] == "DEBUG" for r in rows) / len(rows)
print(f"\n== Sizing: {lines_s:,} lines/s ==\nraw: {gb_day:,.0f} GB/day; DEBUG is {debug_share:.0%} of lines")
after = gb_day * (1 - debug_share * 0.9)                      # keep 10% of DEBUG (sampling)
print(f"sample DEBUG at 10%: {after:,.0f} GB/day")

# assumptions: search cluster incl. replicas ~$0.30 per GB-month, object storage $0.023, archive tier 20% of that
PRICE = {"hot search index (per GB-month)": 0.30, "object storage (per GB-month)": 0.023}
hot_gb = after * 7 * 1.3                                       # 7 days, index overhead ~30%
warm_gb = after * 23 / (len(raw) / pqz)                        # days 8-30 as Parquet on object storage
cold_gb = after * 335 / (len(raw) / pqz)                       # rest of the year
cost = {"hot: 7 days searchable": hot_gb * PRICE["hot search index (per GB-month)"],
        "warm: days 8-30 Parquet, query on demand": warm_gb * PRICE["object storage (per GB-month)"],
        "cold: 1 year Parquet, archive tier": cold_gb * PRICE["object storage (per GB-month)"] * 0.2}
print("\n== Monthly storage cost by tier (illustrative prices) ==")
for k, v in cost.items():
    print(f"{k:42s} ${v:9,.0f}")
everything_hot = gb_day * 365 * 1.3 * PRICE["hot search index (per GB-month)"]
print(f"{'total':42s} ${sum(cost.values()):9,.0f}   vs keeping 1 year of raw logs hot: ${everything_hot:,.0f}")
