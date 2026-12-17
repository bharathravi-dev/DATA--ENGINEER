"""Lab 07 (lesson 08): working with stakeholders, including saying no with reasons.

1. Stakeholder map: power x interest -> how to engage each one.
2. Triage a week of requests against remaining capacity: yes / yes, if / not now / no, with reasons.
3. Every 'no' comes with the underlying need and an alternative.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title

title("1. Stakeholder map (power, interest on 1-5)")
people = {"CFO": (5, 4), "Head of marketing": (4, 5), "City ops lead": (3, 5), "Sales VP": (4, 2),
          "Data science lead": (3, 4), "Security officer": (5, 2), "Finance analyst": (1, 5)}
how = {(True, True): "manage closely: co-design, regular reviews",
       (True, False): "keep satisfied: short updates, involve on risks",
       (False, True): "keep informed: demos, release notes",
       (False, False): "monitor"}
for p, (pw, it) in people.items():
    print(f"  {p:<20} power {pw}  interest {it}  -> {how[(pw >= 4, it >= 4)]}")
print("  The security officer has little interest until something goes wrong, and can stop a launch: keep them")
print("  satisfied early (review the data-flow diagram from lab 02 with them) instead of surprising them late.")

title("2. Triage this week's requests")
cfg = yaml.safe_load(open(ROOT / "models/requests.yaml"))
free = cfg["capacity_days_this_quarter"] - cfg["committed_days"]
print(f"  capacity left this quarter: {free} days")


def decide(r, free):
    score = r["value"] / max(r["effort_days"], 1) - r["risk"] * 0.5
    if r["risk"] >= 5:
        return "no", "it breaks a security or privacy rule as asked", score
    if r["effort_days"] <= 1 and r["aligned"]:
        return "yes", "small and aligned: do it, don't schedule it", score
    if not r["aligned"] and r["effort_days"] > free:
        return "not now", f"it needs {r['effort_days']} days, {free} are left, and it isn't on the roadmap", score
    if r["aligned"] and r["effort_days"] <= free:
        return "yes", "aligned with the roadmap and fits", score
    return "yes, if", "only if something else moves; the requester's leadership decides what", score


decisions = []
for r in sorted(cfg["requests"], key=lambda r: -(r["value"] / max(r["effort_days"], 1))):
    d, why, score = decide(r, free)
    if d == "yes":
        free -= r["effort_days"]
    decisions.append((r, d, why))
    print(f"  {r['id']} {r['who']:<18} {d:<8} {why}")
print(f"  capacity left after yeses: {free} days")
assert [d for r, d, _ in decisions if r["id"] == "R4"] == ["no"]

title("3. Saying no well: the need behind the ask, and an alternative")
ALT = {"R2": "a campaign dashboard refreshed every 15 minutes from the existing stream (3 days), which answers "
             "'is it working by lunch'",
       "R4": "a restaurant-scoped data product: aggregated trends per restaurant, shared through the partner portal, "
             "no PII and no raw table access",
       "R5": "a managed GPU training service in our current cloud, or a scoped ADR if a second cloud is truly needed "
             "(Ch 27 lesson 06)"}
for r, d, why in decisions:
    if d in ("no", "not now"):
        print(f"  {r['id']} '{r['ask']}'")
        print(f"     need: {r['underlying_need']}")
        print(f"     answer: {d.upper()}, because {why}. Instead: {ALT[r['id']]}.")
print("\n  The pattern: acknowledge the goal, give the reason in their terms (cost, risk, what else would slip),")
print("  offer an alternative that meets the real need, and say who can change the priority.")
