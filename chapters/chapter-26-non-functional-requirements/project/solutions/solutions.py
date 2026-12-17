"""Checked solutions for Chapter 26 exercises 1, 2, 5, 7, 9, 11, 13, 14, 16 and 17 (see 14-solutions.md)."""
import io
import json
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "labs"))
import pandas as pd
import nfr
from common import WORK

STREAMS = {"orders": (2, 205), "rider_pings": (40, 180), "app_clicks": (25, 350)}


def ex(n, text):
    print(f"\n-- Exercise {n}: {text}")


ex(1, "halve click bytes (send fewer fields): lake storage at 10M orders/day, 3 years")
before = nfr.lake_storage(nfr.daily_bytes(10_000_000, STREAMS), 7.3, 3) / 1e12
after = nfr.lake_storage(nfr.daily_bytes(10_000_000, {**STREAMS, "app_clicks": (25, 175)}), 7.3, 3) / 1e12
print(f"  {before:.1f} TB -> {after:.1f} TB ({1 - after / before:.0%} less)")
assert 0.25 < 1 - after / before < 0.28

ex(2, "partitions if each consumer handles 4,000 events/s")
eps, mbs = nfr.peak_rates(10_000_000, STREAMS, 4)
p = nfr.partitions_needed(eps, mbs, 4000, 5)
print(f"  peak {eps:,.0f} ev/s -> {p} partitions (was 32 at 2,000 ev/s per consumer)")
assert p == 16

ex(5, "99.9% monthly freshness SLO: budget and the burn rate that empties it in 2 days")
budget = nfr.error_budget(0.999, 30 * 24 * 60)
rate = 30 / 2
print(f"  budget {budget:.1f} bad minutes per 30 days; burn rate {rate:.0f}x empties it in 2 days "
      f"(= {rate * 0.001:.1%} of minutes bad)")
assert round(budget, 1) == 43.2 and rate == 15

ex(7, "make a daily Gold write idempotent with a partition overwrite")
from deltalake import DeltaTable, write_deltalake
p7 = WORK / "sol07"
shutil.rmtree(p7, ignore_errors=True)
day = pd.DataFrame({"day": ["2026-03-05"] * 2, "city": ["Pune", "Delhi"], "net_revenue": [100.0, 200.0]})
for _ in range(3):
    write_deltalake(str(p7), day, mode="overwrite" if p7.exists() else "error",
                    predicate="day = '2026-03-05'" if p7.exists() else None, partition_by=["day"])
t = DeltaTable(str(p7)).to_pyarrow_dataset().to_table().to_pandas()
print(f"  3 runs -> {len(t)} rows, total {t['net_revenue'].sum()}")
assert len(t) == 2 and t["net_revenue"].sum() == 300

ex(9, "restore throughput needed for a 6 TB tier-2 restore within a 4-hour RTO")
fixed = 15 + 30 + 30
need = 6 / ((240 - fixed) / 60)
rpo, rto = nfr.dr_worst_case({"interval_min": 60, "lag_min": 10, "restore_tb_per_hour": need}, 6)
print(f"  {need:.2f} TB/hour -> RTO {rto:.0f} min")
assert abs(rto - 240) < 1e-6

ex(11, "worst-case total backoff for 5 tries, base 0.2 s, cap 10 s (full jitter upper bound)")
waits = [min(10, 0.2 * 2 ** k) for k in range(1, 5)]          # 4 waits between 5 tries
print(f"  waits up to {waits} -> at most {sum(waits):.1f} s per message")
assert abs(sum(waits) - 6.0) < 1e-9

ex(13, "a bucket policy that passes the linter")
good = {"Statement": [
    {"Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::111122223333:role/exports-reader"}, "Action": "s3:GetObject",
     "Resource": "arn:aws:s3:::foodrun-exports/*", "Condition": {"StringEquals": {"aws:SourceVpce": "vpce-0abc"}}},
    {"Effect": "Deny", "Principal": "*", "Action": "s3:*", "Resource": "arn:aws:s3:::foodrun-exports/*",
     "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]}
print(f"  issues: {nfr.lint_bucket_policy(good) or 'none'}")
assert nfr.lint_bucket_policy(good) == []

ex(14, "load the JDBC password from the environment instead of the URL")
fixed_code = 'pw = os.environ["ORDERS_DB_PASSWORD"]\njdbc = f"jdbc:postgresql://orders-db:5432/app"\nprops = {"user": "etl", "password": pw}\n'
print(f"  findings: {nfr.scan_secrets(fixed_code) or 'none'}")
assert nfr.scan_secrets(fixed_code) == []

ex(16, "month-2 cost per 1k orders without the city-ops trigger mistake")
with redirect_stdout(io.StringIO()):
    import lab_09_unit_economics_showback as l9
b = pd.DataFrame(l9.bill)
v = pd.DataFrame(l9.volume)
m2 = b[b["day"] >= pd.Timestamp("2026-01-31").date()].copy()
extra = m2[(m2["resource"] == "dbx-stream-cityops") & (m2["day"] >= pd.Timestamp("2026-02-10").date())]["cost"]
cost_fixed = m2["cost"].sum() - extra.sum() * (0.8 / 1.8)       # remove the 80% uplift
orders = v[v["day"] >= pd.Timestamp("2026-01-31").date()]["orders"].sum()
print(f"  actual {m2['cost'].sum() / (orders / 1000):.3f}; without the mistake {cost_fixed / (orders / 1000):.3f} "
      f"(target 1.10)")
assert cost_fixed / (orders / 1000) < 1.10 < m2["cost"].sum() / (orders / 1000)

ex(17, "serverless break-even when serverless costs 3x per hour")
h = nfr.serverless_breakeven_hours(1.0, 3.0)
print(f"  {h:.0f} busy hours/day ({h / 24:.0%} utilisation)")
assert h == 8

print("\nall checked solutions passed")
