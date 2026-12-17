"""Lab 03 (lesson 03): lint a design doc before a human reviews it.

1. A weak doc: what a reviewer would send back, found in a second.
2. A good doc (docs/finance_revenue_design.md): passes, so the review can be about the design itself.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
from tools.design_doc import lint, sections

for name in ["weak_design.md", "finance_revenue_design.md"]:
    title(f"Lint docs/{name}")
    md = (ROOT / "docs" / name).read_text()
    probs = lint(md)
    secs = sections(md)
    print(f"  {len(md.split())} words, {len(secs)} sections")
    for kind, msg in probs:
        print(f"  [{kind}] {msg}")
    print(f"  -> {'PASS: ready for human review' if not probs else f'{len(probs)} problem(s): send back before review'}")

assert lint((ROOT / "docs/finance_revenue_design.md").read_text()) == []
assert len(lint((ROOT / "docs/weak_design.md").read_text())) >= 12
print("\n  The weak doc lists technology; the good one starts from Finance's problem, compares three options")
print("  (including doing nothing) on the same columns, and says what it will NOT do.")
