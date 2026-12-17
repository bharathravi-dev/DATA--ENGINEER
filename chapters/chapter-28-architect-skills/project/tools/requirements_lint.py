"""Requirements linter (lesson 01): turn a business ask into testable requirements.

A requirement passes when it names WHO uses the data, HOW FRESH, HOW CORRECT, HOW BIG, and WHAT BUDGET, each
with a number and a unit. Vague words ("real-time", "fast", "accurate", "scalable") are flagged with the
question to ask instead.
"""
import re

import yaml

DIMENSIONS = {
    "users": "Who uses it, and how many? (role, count, tool)",
    "freshness": "How old may the newest data be when it is read? (minutes/hours, percentile)",
    "correctness": "What error is acceptable, and what happens to late or wrong data? (tolerance, reconciliation)",
    "volume": "How big now and in 2 years? (events/day, GB/day, retention)",
    "budget": "What may it cost per month or per unit? (currency, unit)",
}
VAGUE = {
    "real-time": "Ask: within how many seconds or minutes, at which percentile, and what happens if late?",
    "real time": "Ask: within how many seconds or minutes, at which percentile, and what happens if late?",
    "fast": "Ask: how fast, measured how (p95 query time, freshness)?",
    "accurate": "Ask: what tolerance, against which source of truth?",
    "scalable": "Ask: to what volume, by when?",
    "cheap": "Ask: what monthly budget or cost per order?",
    "secure": "Ask: which classification, who may read it, which regulations apply?",
    "asap": "Ask: what date, and what happens if it slips?",
    "all data": "Ask: which sources, fields and history are actually needed?",
    "highly available": "Ask: what availability target per month, and what RTO/RPO?",
}
NUMBER = re.compile(r"\d")


def lint(req):
    """req: dict with 'ask' and optional keys for each dimension. Returns a list of (severity, message)."""
    out = []
    for dim, question in DIMENSIONS.items():
        val = req.get(dim)
        if val is None or str(val).strip() == "":
            out.append(("missing", f"{dim}: {question}"))
        elif not NUMBER.search(str(val)):
            out.append(("no number", f"{dim}: '{val}' has no number. {question}"))
    text = " ".join(str(v) for v in req.values()).lower()
    for word, ask in VAGUE.items():
        if re.search(rf"\b{re.escape(word)}\b", text):
            out.append(("vague", f"'{word}': {ask}"))
    return out


def lint_file(path):
    return {r["id"]: lint(r) for r in yaml.safe_load(open(path))["requirements"]}
