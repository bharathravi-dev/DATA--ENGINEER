"""Lab 03 (lesson 04): SLIs, SLOs, error budgets and burn-rate alerts for data products.

A. Batch: gold.city_daily must be ready by 07:00. SLI = share of days on time; SLO 95% over 30 days.
B. Streaming: city-ops freshness. SLI = share of minutes with freshness < 5 min; SLO 99% over 30 days.
   Multi-window burn-rate alerts (the Google SRE workbook pattern) on a simulated incident.
C. SLA vs SLO: the external promise is looser than the internal target.
"""
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title

rnd = random.Random(26)

title("A. Batch SLI/SLO: gold.city_daily ready by 07:00")
days = [date(2026, 1, 1) + timedelta(days=i) for i in range(90)]
finish = {}
for d in days:
    t = datetime.combine(d, datetime.min.time()) + timedelta(hours=5, minutes=rnd.gauss(30, 12))
    if rnd.random() < 0.04:                                   # incidents: skew, upstream late, cluster quota
        t += timedelta(minutes=rnd.uniform(40, 240))
    finish[d] = t
SLO = 0.95
print(f"  {'30-day window ending':<22} {'on time':>8} {'SLI':>7} {'budget (days)':>14} {'used':>5}  status")
for end in [days[29], days[44], days[59], days[74], days[89]]:
    window = [d for d in days if end - timedelta(days=29) <= d <= end]
    ok = sum(finish[d].time() <= datetime.strptime("07:00", "%H:%M").time() for d in window)
    sli = ok / len(window)
    budget = (1 - SLO) * len(window)
    used = len(window) - ok
    status = "ok" if used <= budget else "BUDGET SPENT: freeze risky changes, fix reliability"
    print(f"  {str(end):<22} {ok:>5}/{len(window)} {sli:>7.1%} {budget:>14.1f} {used:>5}  {status}")
print("  95% of 30 days = 1.5 days of budget: one late day is fine, two spend it. Choose SLOs knowing this.")

title("B. Streaming freshness SLO with burn-rate alerts")
MIN = 30 * 24 * 60
fresh = [rnd.uniform(0.5, 3.0) for _ in range(MIN)]           # minutes behind, normal operation
inc_start, inc_len = 20 * 24 * 60 + 18 * 60, 150              # day 20, 18:00, a 2.5-hour incident
for m in range(inc_start, inc_start + inc_len):
    fresh[m] = 5 + (m - inc_start) / 10                       # lag grows during the incident
slow_start, slow_len = 8 * 24 * 60, 3 * 24 * 60               # a slow leak: 3 days at 3% bad minutes
for m in range(slow_start, slow_start + slow_len):
    if rnd.random() < 0.03:
        fresh[m] = 6.0
bad = [f >= 5 for f in fresh]
SLO_S = 0.99
budget_min = (1 - SLO_S) * MIN
print(f"  30 days = {MIN:,} minutes; SLO 99% -> error budget {budget_min:.0f} bad minutes")
print(f"  bad minutes this month: {sum(bad)} ({sum(bad) / budget_min:.0%} of budget)")


def burn(end, window):
    """Burn rate = observed bad fraction / allowed bad fraction, over the last `window` minutes."""
    w = bad[max(0, end - window):end]
    return (sum(w) / len(w)) / (1 - SLO_S) if w else 0.0


RULES = [  # (name, long window, short window, threshold, action) -- SRE workbook defaults for a 30-day SLO
    ("fast burn", 60, 5, 14.4, "PAGE"),
    ("medium burn", 360, 30, 6.0, "PAGE"),
    ("slow burn", 3 * 24 * 60, 360, 1.0, "TICKET"),
]
fired = {}
for m in range(60, MIN):
    for name, lw, sw, thr, action in RULES:
        if name not in fired and burn(m, lw) > thr and burn(m, sw) > thr:
            fired[name] = m
for name, lw, sw, thr, action in RULES:
    m = fired.get(name)
    when = f"day {m // 1440:>2} {m % 1440 // 60:02d}:{m % 60:02d}" if m is not None else "never"
    print(f"  {name:<12} ({lw:>4} min & {sw:>3} min windows, burn > {thr:>4}) -> {action:<6} first fired: {when}")
print(f"  incident started day 20 18:00; the fast-burn page fired "
      f"{fired['fast burn'] - inc_start} min later, the slow leak on day 8 raised only a ticket.")
print("  Why two windows: the long one proves the burn is real, the short one makes the alert stop")
print("  quickly after recovery. Why burn rate: '14.4x for 1 hour' = 2% of the monthly budget gone in an hour.")
assert fired["fast burn"] - inc_start < 30

title("C. SLA vs SLO vs SLI")
rows = [("SLI", "what we measure", "share of minutes with freshness < 5 min", f"{1 - sum(bad) / MIN:.3%} this month"),
        ("SLO", "internal target", "99% over 30 days", "engineering decisions + alerts use this"),
        ("SLA", "external promise", "95% over a calendar month, credits if missed", "looser than the SLO on purpose")]
for r in rows:
    print(f"  {r[0]:<4} {r[1]:<17} {r[2]:<46} {r[3]}")
print("  If the SLA were as tight as the SLO, every missed SLO would cost money. The gap is the safety margin.")
