"""Lab 03: real-time clickstream analytics. A tiny event-time stream processor in plain Python (the logic Spark
Structured Streaming and Flink run for you): 1-minute tumbling windows per city and event type, a watermark,
deduplication within the watermark, late events beyond it, and a batch correction that makes the numbers exact."""
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import click_events, day, title  # noqa: E402

events = click_events(60_000, day(1).replace(hour=19), seed=7, late_fraction=0.02, dup_fraction=0.02)
truth = Counter()
seen_ids = set()
for e in events:
    if e[0] not in seen_ids:
        seen_ids.add(e[0])
        truth[(e[4].replace(second=0, microsecond=0), e[2], e[3])] += 1


class WindowedCounter:
    """Tumbling 1-minute windows on event time, with a watermark = max event time seen - allowed lateness.
    Dedup state (event ids) is kept per open window and dropped when the window closes: bounded memory."""

    def __init__(self, lateness):
        self.lateness, self.max_et, self.peak_state = lateness, None, 0
        self.open, self.ids, self.emitted, self.late = defaultdict(Counter), defaultdict(set), {}, []

    def process(self, e):
        eid, _uid, city, etype, et, _it = e
        if self.max_et is None or et > self.max_et:
            self.max_et = et
        wm = self.max_et - self.lateness
        win = et.replace(second=0, microsecond=0)
        if win + timedelta(minutes=1) <= wm:
            self.late.append(e)                                     # its window is already final: dead-letter it
        elif eid not in self.ids[win]:
            self.ids[win].add(eid)
            self.open[win][(city, etype)] += 1
        for w in [w for w in self.open if w + timedelta(minutes=1) <= wm]:   # close windows behind the watermark
            for (c, t), n in self.open.pop(w).items():
                self.emitted[(w, c, t)] = n
            self.ids.pop(w, None)                                   # state cleanup
        self.peak_state = max(self.peak_state, sum(len(v) for v in self.ids.values()))

    def flush(self):
        for w, cnt in self.open.items():
            for (c, t), n in cnt.items():
                self.emitted[(w, c, t)] = n


def error(result):
    keys = set(truth) | set(result)
    return sum(abs(truth.get(k, 0) - result.get(k, 0)) for k in keys)


title("1. processing-time counting (bucket by when the event arrived): simple and wrong")
pt = Counter()
for e in events:
    pt[(e[5].replace(second=0, microsecond=0), e[2], e[3])] += 1
print(f"  {len(events):,} arrivals ({len(events) - len(seen_ids):,} duplicates); absolute error vs truth: {error(pt):,} events")

title("2. event-time windows with a watermark: the trade-off between latency and completeness")
for secs in (5, 60, 600):
    wc = WindowedCounter(timedelta(seconds=secs))
    for e in events:
        wc.process(e)
    wc.flush()
    peak_state = wc.peak_state
    print(f"  watermark {secs:>3}s: results final {secs:>3}s after the window ends; {len(wc.late):>4} late events dropped; "
          f"error {error(wc.emitted):>4}; dedup state {peak_state:,} ids")
print("  Longer watermark = more complete but later results and more state (memory). 2% of events here arrive")
print("  2-30 minutes late (phones offline), so no reasonable watermark catches all of them.")

title("3. the fix for the stragglers: dead-letter late events, then correct with batch")
wc = WindowedCounter(timedelta(seconds=60))
for e in events:
    wc.process(e)
wc.flush()
corrected = Counter(wc.emitted)
batch = Counter()                                                   # nightly batch: recompute from the raw log (Bronze)
done = set()
for e in events:
    if e[0] not in done:
        done.add(e[0])
        batch[(e[4].replace(second=0, microsecond=0), e[2], e[3])] += 1
print(f"  streaming (60s watermark) error {error(corrected)} of {len(seen_ids):,} events: {1 - error(corrected) / len(seen_ids):.1%} right "
      "within ~1 minute; the missing ones are the late stragglers")
print(f"  nightly batch recompute from the raw event log (Bronze): error {error(batch)}; it overwrites yesterday's aggregates")
print("  That's the pragmatic design: a stream for freshness, the raw log kept so batch can restate history exactly.")
print("  (With Delta/Iceberg the same job can run as streaming and as batch on one table: lesson 25 calls this kappa-ish.)")

title("4. what the dashboard reads")
top = Counter()
for (w, c, t), n in corrected.items():
    if t == "checkout":
        top[c] += n
print("  checkouts per city in the last hour:", dict(top.most_common()))
print("  Serving: pre-aggregated windows in a low-latency store (Druid/Pinot/ClickHouse, or a Delta gold table with")
print("  a SQL warehouse for ~minute freshness). Never let the dashboard scan raw events.")
