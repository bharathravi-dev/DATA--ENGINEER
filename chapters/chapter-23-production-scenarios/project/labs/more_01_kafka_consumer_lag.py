"""Scenario: Kafka consumer lag keeps growing. Measure lag per partition, find the cause, size the fix."""
import random

rnd = random.Random(23)
PARTS, SECONDS = 12, 1800
produce = [400] * PARTS
produce[3] = 2600                                   # one hot key (a big restaurant chain's orders) lands on partition 3
per_consumer_cap = 1500                             # records/s one consumer instance can process


def run(consumers, seconds=SECONDS, start=None):
    lag = list(start or [0] * PARTS)
    owned = {c: [p for p in range(PARTS) if p % consumers == c] for c in range(consumers)}
    for _ in range(seconds):
        for _c, parts in owned.items():
            budget = per_consumer_cap
            for p in parts:
                lag[p] += produce[p] + rnd.randint(-20, 20)
                take = min(lag[p], budget // len(parts))
                lag[p] -= take
                budget -= take
    return lag


print("== Symptom: total lag after 30 minutes ==")
for c in (3, 6, 12, 24):
    lag = run(c)
    worst = max(range(PARTS), key=lambda p: lag[p])
    print(f"consumers={c:2d}: total lag {sum(lag):>10,}  worst partition {worst} lag {lag[worst]:>9,}  "
          f"{'(consumers beyond 12 sit idle)' if c > PARTS else ''}")
print("\nDiagnosis: partition 3 gets 2,600 rec/s but one consumer handles 1,500 rec/s; adding consumers past")
print("12 cannot help (max one consumer per partition). Total produce rate:", sum(produce), "rec/s")

print("\n== Fixes ==")
backlog = 5_000_000
for name, rate in [("faster per-record processing (batch DB writes): 1,500 -> 4,000 rec/s on the hot partition", 4000),
                   ("re-key: salt the hot chain's key over 4 partitions (2,600 -> 650 each)", None)]:
    if rate:
        print(f"{name}: catch-up of a {backlog:,} backlog at {rate - 2600:,} rec/s spare = "
              f"{backlog / (rate - 2600) / 60:.0f} min")
    else:
        print(f"{name}: every partition now under capacity; ordering only per salted key (check consumers can accept that)")
print("Also: alert on lag in time (seconds behind), not only offsets; check consumer rebalances and GC pauses.")
