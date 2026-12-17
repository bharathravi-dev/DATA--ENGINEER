"""Lab 01 (lesson 01): from a business ask to testable requirements.

1. Lint what the business said (v0) and what a requirements interview produced (v1).
2. Turn v1 into the numbers the design needs: peak events per second, storage, and a freshness budget.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
from tools.requirements_lint import lint_file

title("1. Requirements lint: v0 (what was said) vs v1 (after the interview)")
results = lint_file(ROOT / "models/foodrun_requirements.yaml")
for rid, probs in results.items():
    print(f"\n  {rid}: {'PASS' if not probs else f'{len(probs)} problems'}")
    for sev, msg in probs:
        print(f"    [{sev}] {msg}")
assert all(results[r] == [] for r in ["city-ops-v1", "finance-v1"])
assert all(len(results[r]) >= 4 for r in ["city-ops-v0", "finance-v0", "ml-v0"])

title("2. From requirements to design numbers (city-ops-v1)")
orders_day, events_per_order, peak_factor = 1_000_000, 3, 4
avg = orders_day * events_per_order / 86_400
print(f"  order events: {orders_day:,}/day x {events_per_order} events/order = {avg:,.0f}/s average,"
      f" {avg * peak_factor:,.0f}/s at dinner peak (x{peak_factor})")
print(f"  in 2 years (10M/day): {avg * peak_factor * 10:,.0f}/s peak -> size partitions for this now (Ch 26 lesson 02)")
budget = {"ingest (CDC -> Kafka)": 15, "stream trigger interval": 30, "processing": 20, "Delta commit": 10,
          "dashboard cache refresh": 30}
total = sum(budget.values())
print("  freshness budget for p95 < 2 minutes:")
for k, v in budget.items():
    print(f"    {k:<26} {v:>4} s")
print(f"    {'total':<26} {total:>4} s  (margin {120 - total} s)")
assert total <= 120
print("\n  'Real-time' became '2 minutes p95, stale banner above 5'. That number decides the design: a 1-minute")
print("  micro-batch stream is enough; a sub-second system would cost far more and nobody asked for it.")
