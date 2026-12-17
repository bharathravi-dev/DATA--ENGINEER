"""Checked solutions for Chapter 28 exercises marked ✅ (reasoning in 12-solutions.md).
Run from project/: python solutions/solutions.py"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import diagrams
from tools.cost_model import PRICES, TIERS, monthly
from tools.design_doc import sections
from tools.estimate import schedule_with_people
from tools.plain_language import stats
from tools.requirements_lint import lint as lint_req
from tools.review import CODE_RULES, review_code


def show(n, msg):
    print(f"  exercise {n:>2}: {msg}")


# 2. Rewrite ml-v0 as a testable requirement
ml_v1 = dict(ask="The ETA model team gets rider and order features for training and online scoring.",
             users="4 data scientists; the ETA service reads features 200 times per second at peak",
             freshness="online features at most 5 minutes old (p95); training snapshots daily by 04:00",
             correctness="training and online features computed by the same code; drift check under 2% per day",
             volume="10M feature rows/day now, 100M/day in 2 years; 13 months of history",
             budget="under 900 USD/month including the online store")
assert lint_req(ml_v1) == []
show(2, "ml-v1 passes the requirements lint")

# 4. Freshness budget for a 5-minute p95 target: what trigger interval fits with 20% margin?
fixed = {"ingest": 15, "processing": 40, "commit": 10, "cache": 60}
target, margin = 300, 0.2
trigger = int(target * (1 - margin) - sum(fixed.values()))
assert trigger == 115
show(4, f"trigger interval up to {trigger} s (use 60-90 s and keep the rest as margin)")


# 6. Diagram check: every person must receive at least one flow
def people_without_flows(m):
    targets = {f["to"] for f in m["flows"]}
    return [p["name"] for p in m["people"] if p["name"] not in targets]


m = diagrams.load(ROOT / "models/foodrun_platform.yaml")
assert people_without_flows(m) == []
m["people"].append({"name": "Marketing", "description": "campaigns"})
assert people_without_flows(m) == ["Marketing"]
show(6, "a person with no incoming flow is flagged")


# 8. Lint rule: Non-goals needs at least two bullets
def non_goals_ok(md):
    body = next((v for k, v in sections(md).items() if k.lower().startswith("non-goals")), "")
    return len(re.findall(r"(?m)^\s*-\s+\S", body)) >= 2


assert non_goals_ok((ROOT / "docs/finance_revenue_design.md").read_text())
assert not non_goals_ok("## Non-goals\n- only one\n")
show(8, "finance doc has 2 non-goals; a one-bullet section fails")

# 10. Plain-language rewrite
before = ("Leveraging CDC into Kafka and an idempotent Spark micro-batch with MERGE upserts, the lakehouse "
          "achieves sub-two-minute p95 latency for downstream consumers.")
after = ("Changes in the orders app reach the city ops screen in under two minutes, 95 times out of 100. "
         "If a job fails, we can run it again without counting anything twice.")
b, a = stats(before), stats(after)
assert a["flesch"] >= 60 and not a["jargon"] and b["jargon"]
show(10, f"reading ease {b['flesch']} -> {a['flesch']}, jargon {len(b['jargon'])} -> 0")

# 12. PERT vs triangular mean for one task (o, m, p) = (6, 10, 20)
o, mm, p = 6, 10, 20
pert = (o + 4 * mm + p) / 6
tri = (o + mm + p) / 3
sd = (p - o) / 6
assert (round(pert, 2), round(tri, 2), round(sd, 2)) == (11.0, 12.0, 2.33)
show(12, f"PERT mean {pert:.1f} d (sd {sd:.1f}), triangular mean {tri:.1f} d: both above the 'likely' 10")

# 13. Two engineers on the platform plan
plan = yaml.safe_load(open(ROOT / "models/foodrun_platform_plan.yaml"))["tasks"]
likely = {t: v["est"][1] for t, v in plan.items()}
two = schedule_with_people(plan, likely, 2)
assert two == 42
show(13, f"2 engineers: {two:.0f} working days with 'most likely' durations (3 engineers: "
         f"{schedule_with_people(plan, likely, 3):.0f})")

# 15. A review rule for collect()
CODE_RULES.append((r"\.collect\(\)", "major", "issue",
                   "collect() pulls the whole DataFrame to the driver; at 1M+ rows it runs out of memory. "
                   "Aggregate or write in Spark instead."))
f = review_code("rows = df.collect()\n", "job.py")
assert f[0]["severity"] == "major" and "driver" in f[0]["comment"]
show(15, "collect() flagged as major")

# 17. Triage with more capacity: does R2's alternative fit?
cfg = yaml.safe_load(open(ROOT / "models/requests.yaml"))
free = 70 - cfg["committed_days"]                                   # capacity raised to 70 days
yes = [r for r in cfg["requests"] if r["aligned"] and r["risk"] < 5]
free -= sum(r["effort_days"] for r in yes)
alt_r2 = 3
assert free == 18.5 and free >= alt_r2
show(17, f"with 70 days, {free} remain after the yeses: the 3-day R2 alternative fits; R5 (30 d) still doesn't")

# 19. Reserved capacity: 30% off stream compute and Kafka at 10M/day
t10 = next(t for t in TIERS if t["orders"] == 10_000_000)
c = monthly(t10)
base = sum(c.values())
disc = base - 0.3 * (c["stream compute (24x7)"] + c["Kafka"])
per_k_before, per_k_after = base / 300_000, disc / 300_000
assert round(base) == 5977 and round(disc) == 5013
show(19, f"10M/day: {base:,.0f} -> {disc:,.0f} USD/month; per 1,000 orders {per_k_before:.4f} -> {per_k_after:.4f} "
         f"(prices: {PRICES['compute_worker_hour']} USD/worker-hour, placeholders)")

print("all checked solutions pass")
