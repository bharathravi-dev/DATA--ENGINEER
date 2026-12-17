"""Lab 01: back-of-the-envelope sizing for the six designs in this chapter.
Every system design answer starts here: events/day x bytes/event -> throughput, storage, files, partitions, compute."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title  # noqa: E402
from sizing import Workload, human_bytes, monthly_storage_cost, spark_cores_needed  # noqa: E402

WORKLOADS = [
    Workload("batch: 1B app events/day", 1e9, 1_000, peak_factor=3, retention_days=730),
    Workload("clickstream: 200M clicks/day", 2e8, 600, peak_factor=5, retention_days=395),
    Workload("CDC: 50M row changes/day", 5e7, 400, peak_factor=4, retention_days=365),
    Workload("e-commerce DW: 2M orders/day", 2e6, 2_000, peak_factor=6, retention_days=3650),
    Workload("fraud: 20M payments/day", 2e7, 800, peak_factor=8, retention_days=2555),
]

title("1. the arithmetic for 1 billion events per day")
w = WORKLOADS[0]
print(f"  1e9 / 86,400 s = {w.avg_eps:,.0f} events/s on average; x{w.peak_factor:g} peak = {w.peak_eps:,.0f} events/s")
print(f"  x 1 KB = {human_bytes(w.raw_per_day)} raw JSON per day; / {w.compression:g} compression = {human_bytes(w.stored_per_day)} as Parquet/Delta")
print(f"  x {w.retention_days} days = {human_bytes(w.stored_total())} -> about ${monthly_storage_cost(w.stored_total()):,.0f}/month at an example 0.023 $/GB-month")
print(f"  one day in 256 MB files = {w.files_per_day()} files; peak ingress {w.ingress_mb_s():.0f} MB/s -> {w.kafka_partitions()} Kafka partitions at 5 MB/s each")
cores = spark_cores_needed(w.raw_per_day, mb_s_per_core=15, minutes=60)
print(f"  processing 1 day of raw JSON in 60 minutes at ~15 MB/s per core (JSON parsing) needs ~{cores} cores\n  (e.g. {-(-cores // 16)} workers x 16 cores); benchmark one hour of data to replace the 15 MB/s guess")
print("  Memorise: 1 day = 86,400 s (~10^5); 1M/day ~ 12/s; 1B/day ~ 12k/s; 1 KB x 1B = 1 TB.")

title("2. all six workloads")
keys = list(WORKLOADS[0].report().keys())
for w in WORKLOADS:
    r = w.report()
    print(f"  {r['workload']}")
    for k in keys[1:]:
        kk = k if not k.startswith("stored for") else f"stored for retention ({w.retention_days} d)"
        print(f"      {kk:34s} {list(r.values())[keys.index(k)]}")

title("3. migration: how long to copy 2 PB from on-prem Hadoop?")
pb = 2e15
for gbps in (1, 10, 40):
    days = pb * 8 / (gbps * 1e9 * 0.7) / 86_400            # 70% effective link utilisation
    print(f"  {gbps:>2} Gbps link at 70% utilisation: {days:,.0f} days")
print("  -> at 10 Gbps it's ~26 days of continuous copying: plan offline transfer appliances (AWS Snowball, Azure")
print("     Data Box, Google Transfer Appliance) or a dedicated link, and migrate hot data first.")

title("4. sanity checks interviewers like")
print("  - Say your assumptions out loud (bytes/event, peak factor, compression) and round aggressively.")
print("  - Convert to per-second numbers: they decide partitions, consumers and API limits.")
print("  - Convert to files: they decide small-file risk (Ch 11) and compaction schedules.")
print("  - Convert to money: storage is cheap, compute and egress are not.")
