"""Lab 08 (lesson 09): the architect practice ladder.

1. Critique a reference architecture with a fixed rubric: what it shows, what it leaves out, what to ask.
2. Write an ADR for one key decision of the mini project (reuses Ch 25's ADR shape).
"""
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import WORK, title

RUBRIC = {
    "stated_requirements": "Which users, freshness and correctness was this designed for? Do mine match?",
    "scale_numbers": "At what volume was it tested? What breaks first at 10x?",
    "cost_estimate": "What does it cost per month at my volume? Which component dominates?",
    "failure_modes": "What happens when a stream job, a broker or a region fails? RPO/RTO?",
    "data_classification": "Where does PII flow, and how is it masked or restricted?",
    "ownership_and_operations": "Who runs each box, who is on call, how are upgrades done?",
    "alternatives_considered": "Why streaming at all? What simpler design was rejected?",
    "exit_plan": "Which parts are open formats? What does leaving the vendor cost?",
    "components_and_flows": "Are all flows labelled with protocol and data?",
    "managed_services_named": "Are services named, and are they the vendor's own (a sales motive)?",
    "security_boundaries": "Network, identity and encryption boundaries shown?",
    "observability": "Metrics, logs, lineage and data quality shown?",
}

title("1. Critique a reference architecture")
ref = yaml.safe_load(open(ROOT / "models/reference_architecture.yaml"))
shown = [k for k, v in ref["shows"].items() if v]
missing = [k for k, v in ref["shows"].items() if not v]
print(f"  {ref['name']}: shows {len(shown)}/{len(RUBRIC)} rubric items")
print(f"  shows: {', '.join(shown)}")
print("  questions it leaves open (these are the critique):")
for k in missing:
    print(f"    - {RUBRIC[k]}")
assert set(ref["shows"]) == set(RUBRIC)
print("  Reference architectures show components well and leave out requirements, cost, failure and ownership:")
print("  exactly the parts an architect is paid for. They are a starting point, not a design.")

title("2. An ADR for the mini project's key decision")
adr = f"""# ADR 0002: Micro-batch streaming (1 minute) for the city ops view, not sub-second streaming

- Status: accepted
- Date: {date(2026, 12, 15).isoformat()}
- Deciders: data architect, city ops lead, platform team

## Context
City ops needs zone-level order and rider numbers with p95 freshness under 2 minutes (requirement city-ops-v1).
Above 5 minutes the dashboard shows a stale banner. Volume is 1M orders/day now and 10M/day in two years.

## Options
1. Nightly batch: cheapest, but misses the freshness target by hours.
2. Micro-batch stream with a 30-60 s trigger (Spark Structured Streaming, Delta): meets the target with margin
   (freshness budget 105 s of 120 s, lab 01).
3. Sub-second stream processing with a real-time OLAP store: meets a target nobody set, adds a new store and on-call.

## Decision
Option 2.

## Consequences
- Good: one engine and table format for batch and stream; costs about 576 USD/month in stream compute at 1M/day.
- Bad: a 24x7 job with on-call; the 2-minute budget leaves only 15 s of margin, so trigger and cache settings are
  part of the SLO.
- Revisit if a use case needs under 10 s (fraud, dispatch): that would be a new ADR, not an edit of this one.
"""
WORK.mkdir(exist_ok=True)
out = WORK / "0002-micro-batch-for-city-ops.md"
out.write_text(adr)
print(adr)
print(f"  saved to {out.relative_to(ROOT)}. For your portfolio: one ADR per key decision, using Ch 25's adr.py.")
