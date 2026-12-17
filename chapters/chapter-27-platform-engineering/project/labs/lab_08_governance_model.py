"""Lab 08 (lesson 08): a governance operating model that scales: risk-based routing, RACI, and measured flow.

A central review board that reads every change becomes the bottleneck. This lab compares two models
on the same 60 days of FoodRun change requests:
1. Every change goes to a weekly board (central model).
2. Risk-scored routing: low risk is auto-approved by policy checks, medium goes to the domain steward,
   high goes to the board (federated model).
3. A RACI matrix for the decisions a data platform makes, checked for the classic mistakes
   (no one Accountable, two Accountables, no one Responsible).
4. Exception register: every waiver has an owner and an expiry date.
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title

rnd = random.Random(8)
KINDS = {   # kind: (share of requests, base risk)
    "add column (non-PII)": (0.30, 1),
    "new Silver/Gold table": (0.20, 2),
    "change transform logic": (0.18, 2),
    "add PII column": (0.08, 4),
    "grant access to confidential data": (0.10, 3),
    "breaking schema change": (0.06, 4),
    "share data with a partner": (0.03, 5),
    "delete a dataset": (0.05, 3),
}


def make_requests(n=420, days=60):
    kinds, weights = zip(*[(k, v[0]) for k, v in KINDS.items()])
    reqs = []
    for i in range(n):
        k = rnd.choices(kinds, weights)[0]
        reqs.append(dict(id=i, kind=k, day=rnd.randrange(days),
                         critical_consumers=rnd.choice([0, 0, 0, 1, 2, 5]),
                         classification=rnd.choice(["internal", "internal", "confidential", "restricted"]),
                         policy_checks_pass=rnd.random() < 0.9))
    return reqs


def risk(r):
    """0-10. Explainable on purpose: a team must be able to predict where its change will go."""
    s = KINDS[r["kind"]][1]
    s += {"internal": 0, "confidential": 1, "restricted": 2}[r["classification"]]
    s += min(r["critical_consumers"], 3)
    s += 0 if r["policy_checks_pass"] else 2
    return min(s, 10)


def route(r):
    s = risk(r)
    hard_stop = r["classification"] == "restricted" or KINDS[r["kind"]][1] >= 4   # never auto, whatever the score
    if s <= 3 and r["policy_checks_pass"] and not hard_stop:
        return "auto"
    if s <= 6:
        return "steward"
    return "board"


def simulate(reqs, model):
    """Return lead times in days. Board meets weekly (day % 7 == 0) and reviews at most 15 items per meeting.
    Stewards answer within 1-2 days. Auto-approval is same day."""
    lead = []
    queue = []
    by_day = {}
    for r in reqs:
        by_day.setdefault(r["day"], []).append(r)
    for day in range(0, 200):
        for r in by_day.get(day, []):
            path = "board" if model == "central" else route(r)
            if path == "auto":
                lead.append((r, 0, path))
            elif path == "steward":
                lead.append((r, rnd.choice([1, 1, 2]), path))
            else:
                queue.append(r)
        if day % 7 == 0 and queue:
            for r in queue[:15]:
                lead.append((r, day - r["day"], "board"))
            queue = queue[15:]
    return lead, queue


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))] if xs else 0


reqs = make_requests()
title("1 + 2. Central board vs risk-based routing (same 420 change requests, 60 days)")
print(f"  {'model':<10} {'auto':>5} {'steward':>8} {'board':>6} {'p50 days':>9} {'p90 days':>9} {'still queued':>13}")
results = {}
for model in ["central", "federated"]:
    lead, left = simulate(reqs, model)
    paths = [p for _, _, p in lead]
    days_ = [d for _, d, _ in lead]
    results[model] = (lead, left)
    print(f"  {model:<10} {paths.count('auto'):>5} {paths.count('steward'):>8} {paths.count('board') + len(left):>6} "
          f"{pct(days_, .5):>9} {pct(days_, .9):>9} {len(left):>13}")
fed_lead, fed_left = results["federated"]
from collections import Counter
board = Counter(r["kind"] for r, _, p in fed_lead if p == "board")
print("  what reaches the board in the federated model: " + ", ".join(f"{k} {n}" for k, n in board.most_common(4)) + ", ...")
print("  (a 'small' change still goes to the board when it fails policy checks or feeds several critical consumers)")
assert pct([d for _, d, _ in fed_lead], .9) < pct([d for _, d, _ in results['central'][0]], .9)
print("  Central: 60 days of requests take the board ~28 weeks to clear at 15 a meeting.")
print("  The board's capacity (15/week) is fixed. Sending it only high-risk changes is what makes it keep up,")
print("  and the board gets MORE time per risky change, so control goes up while lead time goes down.")

title("Safety check: did anything risky get auto-approved?")
risky_auto = [r for r, _, p in fed_lead if p == "auto" and (r["kind"] in ("add PII column", "share data with a partner",
              "breaking schema change") or r["classification"] == "restricted")]
print(f"  risky changes auto-approved: {len(risky_auto)}")
assert not risky_auto

title("3. RACI for platform decisions (R responsible, A accountable, C consulted, I informed)")
ROLES = ["domain team", "data steward", "platform team", "security", "governance board"]
RACI = {
    "define a data product's schema": "R A C I I".split(),
    "grant access to confidential data": "C R I C A".split(),   # valid, but A sits far from the data (see note)
    "classify a new column": "R A I C I".split(),
    "golden-path module upgrades": "C I A C I".split(),         # deliberately wrong: A but no R
    "break-glass access to prod": "I I R A A".split(),           # deliberately wrong: two A's
    "retire a dataset": "R A C I I".split(),
}
print(f"  {'decision':<36} " + " ".join(f"{r[:9]:>9}" for r in ROLES))
problems = []
for d, row in RACI.items():
    print(f"  {d:<36} " + " ".join(f"{x:>9}" for x in row))
    if row.count("A") != 1:
        problems.append(f"{d}: {row.count('A')} accountable (exactly one is needed)")
    if "R" not in row:
        problems.append(f"{d}: no one responsible (someone must do the work)")
print("  problems found:")
for p in problems:
    print(f"    - {p}")
assert len(problems) == 2
print("  (grant access has R=steward, A=board: legal, but slow; lesson 08 asks whether A belongs with the steward.)")

title("4. Exception register: waivers expire")
today = date(2026, 6, 1)
waivers = [
    dict(id="W-01", rule="KMS encryption", product="marketing.exports", owner="marketing-data", expires=date(2026, 5, 15)),
    dict(id="W-02", rule="freshness SLO", product="riders.shifts", owner="riders-team", expires=date(2026, 7, 1)),
    dict(id="W-03", rule="PII masking", product="support.tickets", owner=None, expires=date(2026, 9, 1)),
    dict(id="W-04", rule="required tags", product="legacy.hive_dump", owner="platform-team", expires=None),
]
for w in waivers:
    issues = []
    if not w["owner"]:
        issues.append("no owner")
    if not w["expires"]:
        issues.append("never expires")
    elif w["expires"] < today:
        issues.append(f"EXPIRED {(today - w['expires']).days} days ago -> enforce the rule")
    elif w["expires"] - today < timedelta(days=45):
        issues.append(f"expires in {(w['expires'] - today).days} days -> remind owner")
    print(f"  {w['id']} {w['rule']:<16} {w['product']:<18} {', '.join(issues) or 'ok'}")
print("  A waiver without an owner and an expiry date is not an exception, it is a new (unwritten) policy.")
