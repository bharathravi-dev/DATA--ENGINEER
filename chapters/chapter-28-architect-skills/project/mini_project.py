"""Chapter 28 mini project (roadmap practice ladder, step 2): a one-page design doc for FoodRun's data
platform, from 1,000 to 10 million orders a day, with a cost estimate.

Everything in the doc that is a number comes from code in this folder:
  requirements  models/foodrun_requirements.yaml (lab 01)
  diagrams      models/foodrun_platform.yaml -> results/foodrun_diagrams.md (lab 02)
  cost          tools/cost_model.py (illustrative prices, ⚠️ VERIFY)
  roadmap       models/foodrun_platform_plan.yaml, Monte Carlo P50/P85 (lab 05)
Then the doc is checked by the design-doc linter (lab 03) and its summary by the plain-language check (lab 04).
Writes results/foodrun_design_doc.md. Exits 1 if the doc fails its own checks.
"""
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from common import title
from tools import diagrams
from tools.cost_model import PRICES, TIERS, monthly, storage_gb
from tools.design_doc import lint
from tools.estimate import pct, simulate
from tools.plain_language import stats
from tools.requirements_lint import lint_file

title("1. Inputs")
reqs = {r["id"]: r for r in yaml.safe_load(open(ROOT / "models/foodrun_requirements.yaml"))["requirements"]}
assert lint_file(ROOT / "models/foodrun_requirements.yaml")["city-ops-v1"] == []
model = diagrams.load(ROOT / "models/foodrun_platform.yaml")
assert diagrams.check(model) == []
(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results/foodrun_diagrams.md").write_text(diagrams.render_markdown(model))
print("  requirements lint: pass; diagram model: pass; diagrams written")

title("2. Cost at four scales")
cost_rows = []
for t in TIERS:
    c = monthly(t)
    total = sum(c.values())
    per_k = total / (t["orders"] * 30 / 1000)
    gb, raw = storage_gb(t["orders"])
    cost_rows.append((t, c, total, per_k, raw))
    print(f"  {t['orders']:>10,} orders/day  {total:>8,.0f} USD/month  {per_k:>6.3f} USD per 1,000 orders  raw {raw:,.2f} GB/day")
per_k = [r[3] for r in cost_rows]
assert per_k == sorted(per_k, reverse=True)      # unit cost falls as volume grows

title("3. Roadmap (team of 3 engineers)")
TEAM = 3
plan = yaml.safe_load(open(ROOT / "models/foodrun_platform_plan.yaml"))
tasks = plan["tasks"]
phase_dates = {}
for ph in plan["phases"]:
    sub = {t: dict(v, deps=[d for d in v["deps"] if tasks[d]["phase"] <= ph]) for t, v in tasks.items() if v["phase"] <= ph}
    s = simulate(sub, n=2000, people=TEAM)
    phase_dates[ph] = (pct(s, .5), pct(s, .85))
    print(f"  phase {ph}: P50 day {phase_dates[ph][0]:.0f}, P85 day {phase_dates[ph][1]:.0f}")


def weeks(days):
    return f"{math.ceil(days / 5)}"


title("4. Write the design doc")
c1m = next(r for r in cost_rows if r[0]["orders"] == 1_000_000)
c10m = next(r for r in cost_rows if r[0]["orders"] == 10_000_000)
c_opt_c = sum(v for k, v in c1m[1].items() if not k.startswith(("stream", "Kafka")))   # option C: no streaming
summary = (f"FoodRun's teams work from spreadsheets and copies of the app database. We propose one data platform "
           f"that grows in steps with order volume, so we only pay for what each stage needs. At today's 1 million "
           f"orders a day it costs about {c1m[2]:,.0f} dollars a month, and at 10 million about {c10m[2]:,.0f} dollars, "
           f"so the cost per order falls by about {(1 - c10m[3] / c1m[3]):.0%}. Finance gets daily revenue in about "
           f"{weeks(phase_dates[1][1])} weeks, and city ops gets a live zone view in about {weeks(phase_dates[2][1])} weeks. "
           f"We ask for approval of phase 1 and a team of three engineers.")
ops, fin = reqs["city-ops-v1"], reqs["finance-v1"]
L = [f"# Design: FoodRun data platform, 1,000 to 10 million orders a day", "",
     "Author: data architect · Status: draft for review · Reviewers: CTO, finance data steward, security, platform team", "",
     "## Summary", summary, "",
     "## Context",
     "Order, rider and payment data live in separate systems. Finance closes the month from spreadsheets (3 analyst-days), "
     "city ops has no live view of rider supply, and data science copies tables by hand. Volume is 1M orders/day and "
     "growing about 3x a year.", "",
     "## Goals",
     "- One trusted place for order, rider, restaurant and payment data, owned by domain teams.",
     "- Finance: exact daily revenue and reconciliation. City ops: live zone dashboard. Data science: features.",
     "- Cost per order falls as volume grows.", "",
     "## Non-goals",
     "- Replacing the app's operational databases or the payments system.",
     "- Sub-second analytics. Nobody asked for it, and it costs a different architecture.",
     "- A second cloud (no residency or contract reason today; revisit by ADR if that changes).", "",
     "## Requirements",
     "| Who | Need | Target |", "|---|---|---|",
     f"| City ops ({ops['users'].split(',')[0]}) | live zone view | {ops['freshness']} |",
     f"| City ops | correctness | {ops['correctness']} |",
     f"| Finance ({fin['users'].split(' and')[0]}) | daily and month-end revenue | {fin['freshness']} |",
     f"| Finance | correctness | {fin['correctness']} |",
     f"| Platform | volume | {ops['volume']} |",
     f"| Platform | availability | ops dashboard 99.5%/month; RPO 15 min for payments data, 24 h for clickstream |",
     f"| Platform | budget | cost per 1,000 orders under 0.10 USD at 1M/day, falling with volume |", "",
     "## Options",
     "| Option | Fits 1M/day | Fits 10M/day | Cost at 1M/day | Team skills | Main risk |", "|---|---|---|---|---|---|",
     "| A. Keep Postgres + spreadsheets | No: reports already slow the app | No | ~110 USD | Have | Outages from analytics load |",
     f"| B. Lakehouse that grows in stages (this doc) | Yes | Yes, with partitions and autoscaling | ~{c1m[2]:,.0f} USD | Mostly have (Spark, SQL) | Scope creep; mitigated by phases |",
     f"| C. Cloud warehouse only, no streaming | Yes for Finance | Live ops view needs extra tooling | ~{c_opt_c:,.0f} USD | Have | Ops freshness target missed |", "",
     "## Decision",
     "Option B, built in phases. It meets both Finance's exactness and city ops' 2-minute freshness, scales by "
     "configuration rather than redesign, and keeps open formats (Delta) as the exit plan. Recorded as ADR 0001 "
     "(lakehouse) and ADR 0002 (micro-batch over sub-second streaming).", "",
     "## Architecture",
     "CDC from the orders database and rider events land in Kafka; a 1-minute micro-batch stream writes Bronze and "
     "Silver Delta tables; nightly dbt/Spark jobs build Gold for Finance; a SQL warehouse serves BI. Diagrams: "
     "[context, containers and data flow](foodrun_diagrams.md). What changes with scale:", "",
     "| Scale | Architecture |", "|---|---|"]
for t, *_ in cost_rows:
    L.append(f"| {t['name']} | {t['arch']} |")
L += ["", "## Cost",
      "| Orders/day | Raw data/day | Monthly cost | Per 1,000 orders | Biggest items |", "|---|---|---|---|---|"]
for t, c, total, pk, raw in cost_rows:
    top = ", ".join(f"{k} {v:,.0f}" for k, v in sorted(c.items(), key=lambda kv: -kv[1])[:2])
    L.append(f"| {t['orders']:,} | {raw:,.2f} GB | {total:,.0f} USD | {pk:.3f} USD | {top} |")
L += ["",
      f"Assumptions: {sum((1 for _ in PRICES))} unit prices in `tools/cost_model.py` (illustrative, ⚠️ VERIFY), "
      "events per order measured in Ch 26, 6x compression, 2.5 layer copies, 1 year retention. Storage is the "
      "end-of-year-1 figure. Engineering salaries are not included and are the largest cost at every scale.", "",
      "## Risks",
      "| Risk | Mitigation |", "|---|---|",
      "| Scope grows to every team's wish list at once | Phases with named users and exit criteria; requests triaged weekly (lab 07) |",
      "| Streaming adds on-call load | Only the ops view streams; everything else is batch; runbooks and SLO burn-rate alerts |",
      "| Rider GPS data is restricted (location) | Masked in Silver, access by role, audited; reviewed with security in week 1 |",
      "| Cost drifts with growth | Tagging and showback per domain from day 1; budget alerts at 80% |", "",
      "## Rollout"]
for ph, goal in plan["phases"].items():
    p50, p85 = phase_dates[ph]
    L.append(f"{ph}. {goal}: P50 week {weeks(p50)}, P85 week {weeks(p85)}. Exit: the named users use it for 2 weeks "
             "and the SLO holds.")
L += ["", "## Open questions",
      "- Does Finance include marketplace fees in net revenue? (Finance, before phase 1)",
      "- Which team owns rider data products: riders or platform? (CTO)",
      "- Do we need EU data residency within two years? If yes, it changes the multi-cloud answer (Legal)."]
doc = "\n".join(L) + "\n"
out = ROOT / "results/foodrun_design_doc.md"
out.write_text(doc)
print(f"  wrote {out.relative_to(ROOT)} ({len(doc.split())} words)")

title("5. The doc checks itself")
probs = lint(doc)
s = stats(summary)
print(f"  design-doc lint: {'PASS' if not probs else probs}")
print(f"  summary: {s['words']} words, reading ease {s['flesch']}, jargon {s['jargon'] or 'none'}")
ok = not probs and s["flesch"] >= 50 and not s["jargon"]
print(f"  -> {'ready for review' if ok else 'fix before sending'}")
sys.exit(0 if ok else 1)
