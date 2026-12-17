"""Lab 05 (lesson 05): estimate with ranges, find the critical path, cut a phased roadmap.

1. Single-number estimate (sum of 'most likely') vs critical path vs Monte Carlo P50/P85.
2. Phases that each end with something a user can use, and the date range for each.
3. What adding a second team does (and doesn't) buy.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
from tools.estimate import critical_path, pct, schedule_with_people, simulate

plan = yaml.safe_load(open(ROOT / "models/foodrun_platform_plan.yaml"))
tasks = plan["tasks"]

title("1. One number vs a range")
likely = {t: v["est"][1] for t, v in tasks.items()}
sum_likely = sum(likely.values())
path, cp = critical_path(tasks, likely)
sims = simulate(tasks)
print(f"  sum of 'most likely' (one person, one task at a time): {sum_likely} working days")
print(f"  critical path with 'most likely' (parallel work):      {cp} days: {' -> '.join(path)}")
print(f"  Monte Carlo over 5,000 runs:  P10 {pct(sims, .1):.0f}  P50 {pct(sims, .5):.0f}  P85 {pct(sims, .85):.0f}  "
      f"P95 {pct(sims, .95):.0f} days")
print(f"  P50 is {pct(sims, .5) - cp:.0f} days later than the 'most likely' critical path: pessimistic tails add up,")
print("  optimistic ones don't. Commit to P85, plan to P50, and say both out loud.")
assert pct(sims, .5) > cp and pct(sims, .85) > pct(sims, .5)

title("2. Phased roadmap")
for ph, goal in plan["phases"].items():
    sub = {t: dict(v, deps=[d for d in v["deps"] if tasks[d]["phase"] <= ph])
           for t, v in tasks.items() if v["phase"] <= ph}
    s = simulate(sub, n=3000)
    names = [t for t, v in tasks.items() if v["phase"] == ph]
    print(f"  Phase {ph}: {goal}")
    print(f"           tasks: {', '.join(names)}")
    print(f"           done by working day P50 {pct(s, .5):.0f} / P85 {pct(s, .85):.0f}")
print("  Each phase ends in something a named user can use, so value arrives early and the plan can change.")

title("3. How many people?")
print("  The critical path assumes every independent task runs in parallel. With a real team size:")
results = {}
for k in [1, 2, 3, 4, 6]:
    results[k] = schedule_with_people(tasks, likely, k)
    print(f"    {k} engineer(s): {results[k]:>4.0f} working days")
assert results[1] == sum_likely and results[6] >= cp
print(f"  Going from 1 to 3 people cuts most of the time; from 4 people on, the critical path ({cp} days) is the floor.")
print("  Real teams also pay onboarding and coordination costs (Brooks's law), which this model leaves out.")
