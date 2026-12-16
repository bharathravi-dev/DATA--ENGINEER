"""More designs 07: multi-region data platform. Replication lag (RPO), transfer cost, and why
active-active writes need a conflict rule. Prices are illustrative assumptions."""
import random


# 1. async replication: changes arrive in bursts, the link drains at a fixed rate
def simulate(link_mb_s, seed=22):
    r = random.Random(seed)
    lag, lags = 0.0, []
    for sec in range(24 * 3600):
        hour = sec // 3600
        rate = 150 + (450 if 19 <= hour <= 22 else 0) + (r.random() < 0.001) * 20_000   # dinner peak + bulk loads
        lag = max(0.0, lag + (rate - link_mb_s) / link_mb_s)                             # seconds of backlog
        lags.append(lag)
    lags.sort()
    return lags


print("== Replication lag (= data lost if the primary region dies now) ==")
print("average change rate ~ 250 MB/s; dinner peak 600 MB/s for 4 hours; rare 20 GB bulk loads")
for link in (400, 700):
    lags = simulate(link)
    print(f"link {link} MB/s: p50 {lags[len(lags) // 2]:.0f}s  p99 {lags[int(0.99 * (len(lags) - 1))]:.0f}s  "
          f"max {lags[-1]:.0f}s")
print("RPO target 5 min: a link sized for the average fails at peak. Size for the peak, check p99 and max.")

# 2. transfer cost
tb, change = 40, 0.02
gb_month = tb * 1000 * change * 30
print(f"\n== Transfer ==\n{tb} TB lake, {change:.0%} changes/day -> {gb_month:,.0f} GB/month cross-region "
      f"-> ${gb_month * 0.02:,.0f}/month at an assumed $0.02/GB (plus a second copy of storage)")

# 3. active-active: the same order updated in two regions during a partition
events = [("ap-south-1", 10.000, "status=picked_up"), ("ap-southeast-1", 10.004, "tip=50"),
          ("ap-south-1", 10.010, "status=delivered")]
lww = {}
for region, _ts, change in sorted(events, key=lambda e: e[1]):
    lww = {"value": change, "region": region}                                          # whole-row last-writer-wins
print("\n== Active-active conflict (one order, two regions) ==")
print(f"row-level last-writer-wins keeps only: {lww['value']} -> the tip update is lost")
merged = {}
for _, _ts, change in sorted(events, key=lambda e: e[1]):
    k, v = change.split("=")
    merged[k] = v                                                                       # field-level merge
print(f"field-level merge keeps: {merged}")
print("Prefer: single writer per entity (home region by city), or CRDT/field-level rules; analytics usually active-passive.")
