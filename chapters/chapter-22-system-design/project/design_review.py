"""A checklist reviewer for a written system design (Markdown). It can't judge whether a design is good; it checks
that you covered what interviewers always probe: the 8 points, numbers, a diagram, trade-offs, and failure stories.
Usage: python design_review.py designs/foodrun_platform.md"""
import re
import sys
from pathlib import Path

CHECKS = {
    "requirements (functional + non-functional)": r"(?i)functional requirements|non-functional",
    "volume (numbers with units)": r"(?i)\d[\d,.]*\s*(k|m|b|million|billion)?\s*(events|orders|rows|records|messages)\s*(/|per)\s*(s|sec|second|day|hour|min)",
    "storage estimate": r"(?i)\d[\d,.]*\s*(gb|tb|pb)\b",
    "latency / freshness target": r"(?i)(latency|freshness|end-to-end).{0,60}\d+\s*(ms|s|sec|seconds|min|minutes|hours?)",
    "schema evolution": r"(?i)schema (evolution|registry|change)",
    "failure handling": r"(?i)(retry|retries|dead.letter|dlq|backoff|checkpoint)",
    "idempotency": r"(?i)idempoten",
    "cost": r"(?i)(cost|\$|usd|₹|inr).{0,80}(month|day|year|tb|per)",
    "security": r"(?i)(encrypt|iam|least privilege|pii|masking|row.level|private endpoint)",
    "monitoring": r"(?i)(monitor|alert|slo|freshness check|data quality)",
    "diagram": r"(?m)^\s*```[\s\S]*?(->|-->|→)[\s\S]*?```",
    "trade-offs / alternatives": r"(?i)(trade-?off|alternative|instead of|why not)",
    "backfill / replay": r"(?i)(backfill|replay|reprocess)",
}


def review(text):
    return {name: bool(re.search(rx, text)) for name, rx in CHECKS.items()}


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "designs" / "foodrun_platform.md")
    res = review(path.read_text())
    for name, ok in res.items():
        print(f"  [{'x' if ok else ' '}] {name}")
    print(f"  {sum(res.values())}/{len(res)} covered in {path.name}")
    sys.exit(0 if all(res.values()) else 1)
