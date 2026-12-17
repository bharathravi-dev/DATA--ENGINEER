"""Design doc linter (lesson 03): the checks a good reviewer runs first, done by code so humans can spend
their review on the actual design.

A design doc passes when it has every required section, at least two real options with a trade-off table,
numeric requirements, a cost estimate, risks with mitigations, a phased rollout, and a short summary.
"""
import re

from tools.requirements_lint import VAGUE

REQUIRED = ["Summary", "Context", "Goals", "Non-goals", "Requirements", "Options", "Decision", "Architecture",
            "Cost", "Risks", "Rollout", "Open questions"]
SUMMARY_MAX_WORDS = 120


def sections(md):
    """{heading: body} for level-2 headings."""
    out, cur = {}, None
    for line in md.splitlines():
        m = re.match(r"^##\s+(.*)", line)
        if m:
            cur = m.group(1).strip()
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _find(secs, name):
    for k, v in secs.items():
        if k.lower().startswith(name.lower()):
            return v
    return None


def lint(md):
    secs = sections(md)
    probs = []
    for r in REQUIRED:
        body = _find(secs, r)
        if body is None:
            probs.append(("missing section", r))
        elif not body:
            probs.append(("empty section", r))
    summary = _find(secs, "Summary") or ""
    if len(summary.split()) > SUMMARY_MAX_WORDS:
        probs.append(("long summary", f"{len(summary.split())} words; a reader decides in {SUMMARY_MAX_WORDS}"))
    options = _find(secs, "Options") or ""
    rows = [l for l in options.splitlines() if l.startswith("|") and not set(l) <= set("|-: ")]
    if len(rows) - 1 < 2:
        probs.append(("one option", "compare at least two real options in a table (doing nothing counts)"))
    reqs = _find(secs, "Requirements") or ""
    lines = reqs.splitlines()
    header_rows = {i - 1 for i, l in enumerate(lines) if l.startswith("|") and set(l.strip()) <= set("|-: ")}
    req_lines = [l for i, l in enumerate(lines) if l.strip().startswith(("-", "|")) and i not in header_rows
                 and not set(l.strip()) <= set("|-: ")]
    no_num = [l.strip() for l in req_lines if not re.search(r"\d", l)]
    for l in no_num:
        probs.append(("requirement without a number", l[:80]))
    cost = _find(secs, "Cost") or ""
    if cost and not re.search(r"(\$|USD|INR|₹|EUR|€)\s?\d|\d[\d,.]*\s?(USD|INR|EUR)", cost):
        probs.append(("cost without money", "give a monthly figure with a currency and its assumptions"))
    risks = _find(secs, "Risks") or ""
    if risks and not any("mitigat" in l.lower() for l in risks.splitlines()):
        probs.append(("risks without mitigations", "each risk needs a mitigation or an owner"))
    rollout = _find(secs, "Rollout") or ""
    if rollout and len(re.findall(r"(?im)^\s*(\d+\.|-|\|)\s*\S", rollout)) < 2:
        probs.append(("big-bang rollout", "split delivery into phases, each with an exit criterion"))
    text = md.lower()
    for word in VAGUE:
        if re.search(rf"\b{re.escape(word)}\b", text):
            probs.append(("vague word", f"'{word}'"))
    return probs
