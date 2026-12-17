"""Lab 06: a real-time fraud detection pipeline. Payments stream in; per-card state gives velocity features
(payments in the last 10 minutes, distinct cities in the last hour, amount vs the card's usual amount); a rule
score decides approve / review / block within a latency budget. Measured against labelled fraud."""
import random
import statistics
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CITIES, title  # noqa: E402

rnd = random.Random(6)
title("1. a day of payments with three injected fraud patterns")
payments, t = [], 0.0
home = {c: rnd.choice(CITIES) for c in range(1, 3001)}
typical = {c: rnd.uniform(200, 900) for c in home}
for _ in range(60_000):
    t += rnd.expovariate(60_000 / 86_400)
    c = rnd.randint(1, 3000)
    payments.append({"ts": t, "card": c, "city": home[c] if rnd.random() < 0.97 else rnd.choice(CITIES),
                     "amount": round(max(50, rnd.gauss(typical[c], typical[c] * 0.3)), 2), "fraud": None})
for c in rnd.sample(list(home), 40):                                      # card testing: many small payments fast
    t0 = rnd.uniform(0, 80_000)
    payments += [{"ts": t0 + k * rnd.uniform(5, 20), "card": c, "city": home[c], "amount": round(rnd.uniform(10, 60), 2),
                  "fraud": "card_testing"} for k in range(12)]
for c in rnd.sample(list(home), 40):                                      # stolen card used in two far cities
    t0 = rnd.uniform(0, 80_000)
    payments += [{"ts": t0 + k * 600, "card": c, "city": rnd.choice([x for x in CITIES if x != home[c]]),
                  "amount": round(typical[c] * rnd.uniform(1, 2), 2), "fraud": "impossible_travel"} for k in range(3)]
for c in rnd.sample(list(home), 60):                                      # account takeover: one huge order
    payments.append({"ts": rnd.uniform(0, 86_000), "card": c, "city": home[c], "amount": round(typical[c] * rnd.uniform(6, 10), 2),
                     "fraud": "big_spike"})
payments.sort(key=lambda p: p["ts"])
n_fraud = sum(1 for p in payments if p["fraud"])
print(f"  {len(payments):,} payments, {n_fraud} fraudulent ({n_fraud / len(payments):.2%})")


class CardState:
    """Per-key state, as a stream processor (Flink keyed state, Spark applyInPandasWithState) or an online
    feature store (Redis/DynamoDB) would hold it."""

    def __init__(self):
        self.recent = deque()                 # (ts, city) within the last hour
        self.n, self.mean, self.m2 = 0, 0.0, 0.0   # running amount stats (Welford)

    def features(self, p):
        while self.recent and self.recent[0][0] < p["ts"] - 3600:
            self.recent.popleft()
        last10 = sum(1 for ts, _ in self.recent if ts >= p["ts"] - 600)
        cities = len({c for _, c in self.recent} | {p["city"]})
        std = (self.m2 / (self.n - 1)) ** 0.5 if self.n > 2 else None
        z = (p["amount"] - self.mean) / std if std else 0.0
        return {"pay_10min": last10, "cities_1h": cities, "amount_z": z, "history": self.n}

    def update(self, p):
        self.recent.append((p["ts"], p["city"]))
        if p["amount"] >= 100:                # keep tiny test payments out of the 'usual amount' baseline
            self.n += 1
            d = p["amount"] - self.mean
            self.mean += d / self.n
            self.m2 += d * (p["amount"] - self.mean)


def score(f):
    s = 0
    s += 40 if f["pay_10min"] >= 4 else 0
    s += 40 if f["cities_1h"] >= 2 else 0
    s += 50 if f["amount_z"] > 4 and f["history"] >= 5 else 0
    return s


title("2. score every payment as it arrives")
state = defaultdict(CardState)
lat, decisions = [], []
for p in payments:
    t0 = time.perf_counter()
    f = state[p["card"]].features(p)
    s = score(f)
    decision = "block" if s >= 80 else "review" if s >= 40 else "approve"
    state[p["card"]].update(p)
    lat.append((time.perf_counter() - t0) * 1e6)
    decisions.append((p, decision))
print(f"  scoring latency per payment: p50 {statistics.median(lat):.1f} µs, p99 {sorted(lat)[int(len(lat) * 0.99)]:.1f} µs (in-process)")
print("  In production the budget is ~50-200 ms end to end for the payment API: state lookups (Redis/DynamoDB),")
print("  a model call, and the network dominate, not the arithmetic.")

title("3. how good is it?")
flag = [(p, d) for p, d in decisions if d != "approve"]
tp = sum(1 for p, _ in flag if p["fraud"])
print(f"  flagged {len(flag):,}: precision {tp / len(flag):.1%}, recall {tp / n_fraud:.1%}")
by = defaultdict(lambda: [0, 0])
for p, d in decisions:
    if p["fraud"]:
        by[p["fraud"]][0] += 1
        by[p["fraud"]][1] += d != "approve"
for k, (n, caught) in by.items():
    print(f"    {k:18s} caught {caught}/{n}")
fp = [p for p, d in flag if not p["fraud"]]
print(f"  false positives: {len(fp)} genuine payments sent to review/block ({len(fp) / (len(payments) - n_fraud):.2%} of genuine)")
blk = [p for p, d in decisions if d == "block"]
tpb = sum(1 for p in blk if p["fraud"])
print(f"  'block' alone (score >= 80): {len(blk)} payments, precision {tpb / max(1, len(blk)):.1%}, recall {tpb / n_fraud:.1%}")
print("  Thresholds trade fraud losses against blocked genuine customers and review-team cost: a business decision.")
print("  The first payments of each card-testing burst and of each trip get through: velocity rules need history.")
print("  That's why real systems combine rules with a model trained on labelled outcomes (chargebacks arrive weeks")
print("  later: the label pipeline is a data engineering problem too) and send 'review' to humans.")
