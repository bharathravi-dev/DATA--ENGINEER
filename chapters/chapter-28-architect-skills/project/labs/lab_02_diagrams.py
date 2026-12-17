"""Lab 02 (lesson 02): C4 and data-flow diagrams as code, with checks.

1. Check a first draft model: the problems a reviewer would raise, found by code.
2. Render FoodRun's model to Mermaid (C4 level 1 and 2, data flow) into results/foodrun_diagrams.md.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
from tools import diagrams

title("1. Review the draft model")
draft = diagrams.load(ROOT / "models/foodrun_platform_draft.yaml")
probs = diagrams.check(draft)
for p in probs:
    print(f"  - {p}")
print(f"  {len(probs)} problems: unknown boxes, flows with no protocol or classification, orphan boxes, no owners.")
assert len(probs) >= 6

title("2. Render the reviewed model")
m = diagrams.load(ROOT / "models/foodrun_platform.yaml")
assert diagrams.check(m) == [], diagrams.check(m)
(ROOT / "results").mkdir(exist_ok=True)
out = ROOT / "results/foodrun_diagrams.md"
out.write_text(diagrams.render_markdown(m))
print(f"  model passes all checks; wrote {out.relative_to(ROOT)} (open it on GitHub or in VS Code to see the diagrams)")
print("\n  Level 1 (context), first lines:")
for line in diagrams.context(m).splitlines()[:6]:
    print(f"    {line}")
heavy = [f for f in m["flows"] if f["classification"] in ("confidential", "restricted")]
print(f"\n  {len(heavy)} of {len(m['flows'])} flows carry confidential or restricted data: those hops need encryption,")
print("  access control and audit (Ch 26). The data-flow diagram shows a security reviewer exactly where.")
