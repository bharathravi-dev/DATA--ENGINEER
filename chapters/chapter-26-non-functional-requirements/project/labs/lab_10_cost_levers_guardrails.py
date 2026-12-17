"""Lab 10 (lesson 12): FinOps part 2: the cost levers and the guardrails that keep them pulled.

⚠️ VERIFY: all prices are ILLUSTRATIVE ratios, not current list prices. The shapes of the results are the lesson.
A. Storage tiers + lifecycle rules, including retrieval costs (when archiving costs MORE).
B. Right-sizing from utilisation metrics.
C. Spot vs on-demand, with interruptions and retry overhead (simulated).
D. Serverless vs provisioned: the break-even utilisation.
E. Guardrails as code: a cluster policy linter.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title

title("A. Storage tiers and lifecycle (100 TB lake, 12 months)")
TIERS = {   # per TB-month storage, per TB retrieved, minimum days
    "hot": (23.0, 0.0, 0), "cool": (12.5, 10.0, 30), "archive": (2.0, 90.0, 180)}
# share of data by age, and how often that data is read per month (fraction of it retrieved)
AGE = [("0-30 days", 0.08, 3.0), ("1-6 months", 0.32, 0.50), ("6-12 months", 0.25, 0.02), ("> 1 year", 0.35, 0.001)]
LAKE_TB = 100


def monthly(policy):
    total = 0.0
    for (band, share, reads), tier in zip(AGE, policy):
        store, retrieve, _ = TIERS[tier]
        total += LAKE_TB * share * (store + reads * retrieve)
    return total


POLICIES = {"all hot": ["hot"] * 4, "lifecycle: hot/cool/archive": ["hot", "cool", "archive", "archive"],
            "over-eager: archive after 30 days": ["hot", "archive", "archive", "archive"]}
for name, pol in POLICIES.items():
    print(f"  {name:<36} {monthly(pol):>9,.0f} / month")
hot_b = LAKE_TB * AGE[1][1] * (TIERS["hot"][0] + AGE[1][2] * TIERS["hot"][1])
arch_b = LAKE_TB * AGE[1][1] * (TIERS["archive"][0] + AGE[1][2] * TIERS["archive"][1])
print(f"  The sensible lifecycle saves about 60%. Archiving the 1-6 month band, which is still read, costs")
print(f"  {arch_b:,.0f}/month vs {hot_b:,.0f} hot: retrieval fees dominate. Check access logs before writing lifecycle rules.")

title("B. Right-sizing from utilisation (14 days of metrics)")
rnd = random.Random(10)
clusters = {"orders-etl": (16, 0.22, 0.30), "payouts": (8, 0.71, 0.65), "bi-warehouse": (10, 0.35, 0.80),
            "ml-feature": (32, 0.12, 0.18)}           # workers, avg CPU, avg memory
print(f"  {'cluster':<14} {'workers':>8} {'cpu':>6} {'mem':>6}  recommendation")
for name, (w, cpu, mem) in clusters.items():
    peak = max(cpu, mem)
    target = 0.7
    new_w = max(2, round(w * peak / target))
    rec = "keep" if new_w >= w else f"-> {new_w} workers (saves {(w - new_w) / w:.0%})"
    if mem > 0.75:
        rec += "; memory-bound: use memory-optimised nodes, not more nodes"
    print(f"  {name:<14} {w:>8} {cpu:>6.0%} {mem:>6.0%}  {rec}")
print("  Size to the busiest resource at ~70% peak. Check after the change: a job that now spills to disk")
print("  can cost more than the nodes you removed (Ch 11).")

title("C. Spot vs on-demand for a 2-hour nightly batch (simulated 365 nights)")
ON_DEMAND, SPOT = 1.0, 0.35             # price per node-hour, relative
for p_interrupt in [0.05, 0.20, 0.50]:
    cost_spot, late = 0.0, 0
    for _ in range(365):
        hours, done = 0.0, False
        while not done:
            if rnd.random() < p_interrupt:      # interrupted somewhere in the run: lose the work so far
                hours += rnd.uniform(0.2, 2.0)
            else:
                hours += 2.0
                done = True
        cost_spot += hours * SPOT * 10
        late += hours > 3
    cost_od = 365 * 2.0 * ON_DEMAND * 10
    print(f"  interruption chance {p_interrupt:4.0%}: spot {cost_spot:>7,.0f} vs on-demand {cost_od:>7,.0f} "
          f"({1 - cost_spot / cost_od:+.0%} saved), runs over 3 h: {late}")
print("  Spot wins on cost even with interruptions, but late runs can break the SLO (lesson 04). Common setup:")
print("  on-demand driver + spot workers with fallback, and checkpointed or idempotent stages so retries resume.")

title("D. Serverless vs provisioned: break-even utilisation")
PROV_HOUR, SERVERLESS_HOUR = 1.0, 2.2   # provisioned runs 24x7; serverless bills only busy hours at a premium
print(f"  {'busy hours/day':>15} {'provisioned':>12} {'serverless':>11}  cheaper")
for busy in [1, 4, 8, 11, 16, 24]:
    prov = 24 * PROV_HOUR
    srv = busy * SERVERLESS_HOUR
    print(f"  {busy:>15} {prov:>12.1f} {srv:>11.1f}  {'serverless' if srv < prov else 'provisioned'}")
print(f"  break-even at {24 * PROV_HOUR / SERVERLESS_HOUR:.1f} busy hours/day ({PROV_HOUR / SERVERLESS_HOUR:.0%} "
      "utilisation). Spiky BI and dev work: serverless. Always-on streams: provisioned.")

title("E. Guardrails: lint cluster definitions against the platform's policy")
POLICY = dict(max_workers=20, max_autotermination_min=60, required_tags={"team", "pipeline", "env"},
              allowed_node_types={"m6i.xlarge", "m6i.2xlarge", "r6i.2xlarge"})
CLUSTERS = [
    dict(name="orders-etl", workers=8, autotermination=30, node="m6i.2xlarge", tags={"team": "orders", "pipeline": "silver", "env": "prod"}, spot=True),
    dict(name="ml-explore", workers=64, autotermination=0, node="p4d.24xlarge", tags={"team": "ml"}, spot=False),
    dict(name="adhoc-asha", workers=4, autotermination=240, node="m6i.xlarge", tags={}, spot=True),
]
for c in CLUSTERS:
    errs = []
    if c["workers"] > POLICY["max_workers"]:
        errs.append(f"workers {c['workers']} > {POLICY['max_workers']}")
    if not 0 < c["autotermination"] <= POLICY["max_autotermination_min"]:
        errs.append(f"auto-termination {c['autotermination']} min (must be 1-{POLICY['max_autotermination_min']})")
    if c["node"] not in POLICY["allowed_node_types"]:
        errs.append(f"node type {c['node']} not allowed (GPU needs an approved exception)")
    missing = POLICY["required_tags"] - set(c["tags"])
    if missing:
        errs.append(f"missing tags {sorted(missing)}")
    print(f"  {c['name']:<12} {'ok' if not errs else 'BLOCKED: ' + '; '.join(errs)}")
print("  Databricks cluster policies, AWS SCPs / Azure Policy, warehouse resource monitors and query timeouts")
print("  enforce this at creation time. Guardrails beat reminders: the cheapest cluster is one that can't be")
print("  created wrong.")
