"""Lab 11: the cost levers common to every cloud, with FoodRun numbers: spot/preemptible capacity, autoscaling,
auto-termination, and storage tiers with lifecycle rules.
⚠️ VERIFY: every price is an illustrative assumption (they vary by region, instance family, and over time).
What matters is the relative effect of each lever and the risks that come with it."""

# ---------- compute: a nightly Spark job and an interactive cluster ----------
NODE_ON_DEMAND = 0.50      # USD/hour for one worker VM (e.g. 8 vCPU / 64 GB), ⚠️ VERIFY
SPOT_DISCOUNT = 0.70       # spot/preemptible often 60-90% cheaper, ⚠️ VERIFY
PLATFORM_FEE = 0.30        # e.g. Databricks DBUs or EMR fee per node-hour, ⚠️ VERIFY (charged on spot nodes too)
DAYS = 30


def monthly(nodes, hours, spot_share=0.0, fee=True):
    vm = nodes * hours * DAYS * NODE_ON_DEMAND * (1 - spot_share * SPOT_DISCOUNT)
    return vm + (nodes * hours * DAYS * PLATFORM_FEE if fee else 0)


print("== nightly ETL: 20 workers x 3 h ==")
base = monthly(20, 3)
for label, cost in [("all on-demand", base),
                    ("driver + 2 workers on-demand, 18 workers spot", monthly(20, 3, spot_share=18 / 20)),
                    ("spot + right-sized to 12 workers (job was I/O bound)", monthly(12, 3.4, spot_share=10 / 12))]:
    print(f"    {label:58s} USD {cost:>8,.0f}/month  ({cost / base:5.0%})")
print("    Risk: spot nodes can be reclaimed with ~2 min notice (AWS) / 30 s (GCP, Azure). Spark recomputes lost tasks,")
print("    so keep the DRIVER on-demand, use spot for stateless workers, enable fallback to on-demand, and avoid spot for")
print("    streaming jobs with tight latency SLAs.")

print("\n== interactive cluster used by analysts 09:00-18:00 on workdays ==")
always_on = 8 * 24 * DAYS * (NODE_ON_DEMAND + PLATFORM_FEE)
work_hours = 8 * 9 * 22 * (NODE_ON_DEMAND + PLATFORM_FEE)
autoscale = (2 * 9 * 22 + 6 * 3 * 22) * (NODE_ON_DEMAND + PLATFORM_FEE)       # 2 nodes baseline, 8 during 3 busy hours
for label, cost in [("8 nodes, never terminated", always_on),
                    ("8 nodes, auto-terminate after 30 min idle (workday hours only)", work_hours),
                    ("autoscale 2-8 nodes + auto-terminate", autoscale)]:
    print(f"    {label:66s} USD {cost:>8,.0f}/month")
print("    Or a serverless SQL warehouse / serverless compute: billed per use, starts in seconds.")

# ---------- storage tiers ----------
TB = 1000
price = {"hot": 0.023, "cool/IA": 0.0125, "archive-instant": 0.004, "deep archive": 0.00099}   # USD per GB-month, ⚠️ VERIFY
print("\n== storage: 200 TB of raw order files, growing 5 TB/month, rarely read after 30 days ==")
hot = 200 * TB * price["hot"]
tiered = (5 * TB * price["hot"] + 10 * TB * price["cool/IA"] + 45 * TB * price["archive-instant"] + 140 * TB * price["deep archive"])
print(f"    everything in hot storage                                   USD {hot:>8,.0f}/month")
print(f"    lifecycle: 30 d hot -> IA, 90 d -> archive-instant, 1 y -> deep USD {tiered:>8,.0f}/month")
print("    Watch out: retrieval fees, minimum storage durations (early deletion charges), per-object transition fees")
print("    (millions of tiny files can cost more to transition than they save: compact first), and deep-archive")
print("    restore times of hours. Keep curated Parquet/Delta in hot; tier the raw landing zone.")

print("""
Checklist that applies on AWS, Azure and GCP:
  compute  spot for workers, right-size (look at CPU/memory/spill metrics), autoscaling, auto-termination,
           serverless for spiky work, reserved/savings plans for the steady baseline
  storage  lifecycle tiers, delete temp/staging data, compact small files, compress (Parquet + zstd/snappy)
  network  keep compute in the same region as data (cross-region and internet egress cost money), use private
           endpoints / gateway endpoints (S3 gateway endpoints are free; NAT gateway data processing is not)
  people   tags/labels on every resource, budgets and alerts, a monthly cost review per team (FinOps)""")
