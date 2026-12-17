"""Lab 04 (lesson 04): explaining a trade-off to non-technical people.

1. The same decision written for engineers and for the CFO: readability and jargon measured.
2. A trade-off table translated from engineering columns into business columns.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title
from tools.plain_language import JARGON, stats

ENGINEER = ("We will implement an idempotent nightly batch on the lakehouse using dbt with MERGE-based upserts into "
            "Delta tables, orchestrated by an Airflow DAG, rather than a Spark Structured Streaming pipeline with "
            "CDC from Kafka, because the SLO is a 07:00 freshness target and micro-batch latency provides no "
            "incremental value while increasing operational complexity and egress-adjacent compute costs.")
CFO = ("Finance needs exact revenue by 7 every morning. A nightly job gives exactly that, for about 210 dollars a "
       "month. A live version would cost about 1,300 dollars a month and take four more weeks, and nobody in "
       "Finance needs numbers during the day. If that changes, we can add the live version later on top of "
       "the same data. We recommend the nightly job.")

title("1. Same decision, two audiences")
for name, text in [("for engineers", ENGINEER), ("for the CFO", CFO)]:
    s = stats(text)
    print(f"  {name:<14} words={s['words']:>3}  sentences={s['sentences']}  words/sentence={s['words_per_sentence']:>5}"
          f"  reading ease={s['flesch']:>6}  jargon={len(s['jargon'])}")
    for j in s["jargon"]:
        print(f"      '{j}' -> say '{JARGON[j]}'")
e, c = stats(ENGINEER), stats(CFO)
assert c["flesch"] > e["flesch"] + 30 and not c["jargon"]
print("  Reading ease: 60+ is plain English, below 30 is academic. The CFO version leads with the need,")
print("  gives two numbers the CFO cares about (money and time), names the option given up, and recommends.")

title("2. Translate the trade-off table")
rows = [
    ("Nightly batch", "07:00", "exact", "210 USD", "6 weeks", "low"),
    ("Live streaming", "2 min", "exact after late data", "1,300 USD", "10 weeks", "higher"),
    ("Keep spreadsheets", "monthly", "misses refunds", "0", "1 week", "people risk"),
]
print(f"  {'option':<18} {'numbers ready':<16} {'right to the rupee?':<22} {'per month':>10} {'time to build':>13}  risk")
for o, fresh, corr, cost, eff, risk in rows:
    fresh_b = {"07:00": "every 7 am", "2 min": "within minutes", "monthly": "once a month"}[fresh]
    corr_b = {"exact": "yes", "exact after late data": "yes, by next morning", "misses refunds": "no"}[corr]
    print(f"  {o:<18} {fresh_b:<16} {corr_b:<22} {cost:>10} {eff:>13}  {risk}")
print("  Same facts, business words. Keep the engineering table in the design doc's appendix for reviewers.")
