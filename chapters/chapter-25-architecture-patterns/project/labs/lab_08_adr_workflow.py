"""Lab 08 (lesson 08): the ADR workflow with adr.py, on a scratch copy of project/adrs/.

1. Lint the four FoodRun ADRs (they pass).
2. `new` creates ADR 0005 from the template; lint fails until it's filled in.
3. A rushed ADR (one option, no downsides) is caught by the linter.
4. Production shows Spark's p99 at 9 s for the fraud rule, so ADR 0005 supersedes ADR 0002's fraud part.
5. Regenerate the index.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import adr
from common import WORK, title

d = WORK / "lab08_adrs"
shutil.rmtree(d, ignore_errors=True)
shutil.copytree(ROOT / "adrs", d)

title("1. Lint the existing ADRs")
assert adr.lint(d) == 0

title("2. A new ADR from the template")
p = adr.new(d, "Move the fraud rule to a record-at-a-time engine", today="2026-12-15")
print(f"  created {p.name}")
assert adr.lint(d) == 1
print("  (the template fails on purpose: placeholders mean it isn't written yet)")

title("3. A rushed ADR")
rushed = d / "0006-use-kafka.md"
rushed.write_text("""# ADR 0006: Use Kafka

- Status: Accepted
- Date: 15/12/2026
- Deciders: me

## Context
We need streaming.

## Options considered
- **Kafka**: everyone uses it.

## Decision
We will use Kafka.

## Consequences
### Positive
- Industry standard.
""")
adr.lint(d)
rushed.unlink()

title("4. Fill in ADR 0005 and supersede ADR 0002")
p.write_text("""# ADR 0005: Move the fraud rule to a record-at-a-time engine

- Status: Accepted
- Date: 2026-12-15
- Deciders: data platform team, fraud team

## Context
ADR 0002 put all streams on Spark Structured Streaming and said the fraud rule would move if p99 latency went
over five seconds. Production p99 for the fraud rule is nine seconds during the dinner peak (micro-batches grow
with load). The ops dashboard is fine at 40 seconds.

## Options considered
- **Apache Flink for the fraud rule only**: millisecond latency and keyed state; a second engine for one use case.
- **Tune Spark (smaller triggers, more executors)**: no new engine; tests got p99 to six seconds at twice the cost.
- **Rule inside the order service**: lowest latency; fraud logic owned by the app team, not the fraud team.

## Decision
We will run **Apache Flink for the fraud rule only** and keep Spark Structured Streaming for every other stream.
This restates ADR 0002 with that one exception, so it replaces ADR 0002 as the current streaming decision.

## Consequences
### Positive
- Fraud p99 target met with headroom; the fraud team owns the rule.

### Negative
- A second streaming engine to run, monitor and staff; we will hire or train one Flink-capable engineer.
""")
adr.supersede(d, 2, 5)
print("  ADR 0002 status now:", adr.parse(next(d.glob("0002-*")))["meta"]["Status"])
print("  ADR 0005 header:", [l for l in p.read_text().splitlines() if l.startswith("- Supersedes")][0])
assert adr.lint(d) == 0
print("  Never edit an accepted ADR's decision: write a new one and link them. History is the point.")

title("5. Index")
print(adr.index(d))
