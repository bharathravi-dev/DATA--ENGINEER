"""Lab 06 (lesson 06 and 07): reviewing code and designs, and turning reviews into mentoring.

1. Review a junior's pull request: findings by severity, written to teach.
2. A design review: what to say first (the draft diagram model and the weak design doc from labs 02-03).
3. A growth plan from a skills matrix.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
from tools import diagrams
from tools.design_doc import lint
from tools.review import review_code, summarise

title("1. Code review: docs/pr_daily_revenue.py")
src = (ROOT / "docs/pr_daily_revenue.py").read_text()
findings = review_code(src, "pr_daily_revenue.py")
main, rest = summarise(findings)
for f in main:
    print(f"  {f['label']} ({f['severity']}) {f['where']}: {f['comment']}")
if rest:
    print(f"  + {len(rest)} smaller points, in one comment:")
    for f in rest:
        print(f"      line {f['where'].split(':')[-1]}: {f['comment']}")
assert [f["severity"] for f in findings][:2] == ["blocking", "blocking"]
print("\n  Order matters: the two blocking issues (a secret, double-counting on re-run) first. Questions instead of")
print("  orders where the author can find the answer. Nits grouped in one line, so they don't drown the rest.")

title("2. Design review: lead with the few things that change the design")
probs = lint((ROOT / "docs/weak_design.md").read_text())
model_probs = diagrams.check(diagrams.load(ROOT / "models/foodrun_platform_draft.yaml"))
first = [p for p in probs if p[0] in ("missing section", "one option")]
print(f"  The linter found {len(probs)} doc problems and {len(model_probs)} diagram problems. Don't send {len(probs) + len(model_probs)} comments.")
print("  Send three:")
print("    1. What problem, for whom? Start from Finance's close, with numbers (freshness, correctness, budget).")
print("    2. Compare at least two options, including the simplest. Why streaming, if Finance needs 07:00?")
print("    3. What will this NOT do? The scope (feature store, vector DB, 'all data') is three projects.")
print(f"  Then attach the full lint output ({len(first)} missing pieces) for the author to work through.")

title("3. From review to mentoring: a growth plan")
skills = {"SQL": 4, "Python": 3, "testing": 1, "data modelling": 3, "idempotency/reliability": 1, "security": 2,
          "writing design docs": 2, "estimating": 2}
targets = {"SQL": 4, "Python": 4, "testing": 3, "data modelling": 3, "idempotency/reliability": 3, "security": 3,
           "writing design docs": 3, "estimating": 3}
gaps = sorted(((targets[s] - v, s) for s, v in skills.items() if targets[s] > v), reverse=True)
print("  skill                        now  target")
for s, v in skills.items():
    print(f"  {s:<28} {v:>3} {targets[s]:>7}{'   <- focus' if s in [g[1] for g in gaps[:2]] else ''}")
stretch = {"testing": "add unit + re-run tests to this PR, then to one more pipeline (Ch 2 L16, Ch 27 lesson 04)",
           "idempotency/reliability": "fix the append, then own one backfill end to end with a runbook"}
print("  Next 6 weeks (two gaps at a time, both tied to real work):")
for _, s in gaps[:2]:
    print(f"    - {s}: {stretch[s]}")
print("  Review the plan every two weeks; the review comments above become the first lessons.")
