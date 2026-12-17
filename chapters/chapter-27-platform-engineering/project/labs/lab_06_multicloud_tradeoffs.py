"""Lab 06 (lesson 06): multi-cloud and hybrid: when it's worth it, in numbers.

⚠️ VERIFY: egress and price numbers are ILLUSTRATIVE ratios. The point is the shape: data gravity and duplicated effort.
A. Query data across clouds vs replicate it: monthly egress cost by access pattern.
B. The hidden cost of 'portable everywhere': people and platform duplication.
C. A quick decision rule.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title

EGRESS_PER_GB = 0.09          # internet / inter-cloud egress, per GB (illustrative)
STORAGE_PER_GB = 0.023        # per GB-month

title("A. Data gravity: an analytics team in cloud B reads FoodRun's lake in cloud A")
print(f"  {'pattern':<52} {'GB moved/month':>15} {'egress/month':>13}")
patterns = [
    ("dashboards scan 200 GB of Gold, 30x a day", 200 * 30 * 30),
    ("ML training reads 5 TB of features weekly", 5_000 * 4),
    ("replicate Gold once (300 GB) + daily delta (10 GB)", 300 + 10 * 30),
    ("replicate whole lake (30 TB) + daily delta (1 TB)", 30_000 + 1_000 * 30),
]
for name, gb in patterns:
    print(f"  {name:<52} {gb:>15,} {gb * EGRESS_PER_GB:>13,.0f}")
rep_gold = (300 + 10 * 30) * EGRESS_PER_GB + 300 * STORAGE_PER_GB
print(f"  Querying across clouds repeatedly costs far more than replicating the small, hot subset once")
print(f"  (Gold replica incl. storage: about {rep_gold:,.0f}/month vs {200 * 30 * 30 * EGRESS_PER_GB:,.0f} for remote dashboards).")
print("  Compute goes to the data, not the other way round. Zero-copy sharing protocols help but still bill egress.")

title("B. What 'run on every cloud' really costs")
items = [("platform engineers to keep 2 stacks equal", 3, 2), ("IaC modules per cloud", 1, 2),
         ("security baselines + audits", 1, 2), ("on-call rotations", 1, 2), ("training / hiring breadth", 1, 1.5)]
print(f"  {'item':<44} {'1 cloud':>8} {'2 clouds':>9}")
for name, base, mult in items:
    print(f"  {name:<44} {base:>8} {base * mult:>9.1f}")
print("  Using lowest-common-denominator services to stay portable also means giving up each cloud's best")
print("  managed services, which is usually where the productivity was.")

title("C. A decision rule")
reasons = {
    "regulation or a customer contract requires it (data residency, sovereign cloud)": True,
    "an acquisition brought a second cloud": True,
    "one specific service is far better elsewhere (e.g. an AI service)": "for that workload only",
    "on-prem data must stay on-prem (hybrid)": True,
    "'avoid lock-in' in general": False,
    "negotiating leverage with the vendor": "rarely worth a second platform",
}
for r, ok in reasons.items():
    verdict = "yes" if ok is True else ("no" if ok is False else ok)
    print(f"  {r:<82} -> {verdict}")
print("  Default: one primary cloud, open formats (Delta/Iceberg) and IaC for the exit plan; add a second")
print("  cloud for a named reason, scoped to the workloads that need it. Record it in an ADR (Ch 25).")
