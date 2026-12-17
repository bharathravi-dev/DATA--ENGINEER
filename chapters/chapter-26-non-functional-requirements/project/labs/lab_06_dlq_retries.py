"""Lab 06 (lesson 07): failure handling: transient errors, poison messages, retries with backoff, a DLQ.

10,000 order messages; 3% hit a flaky enrichment API (transient), 0.5% are malformed (poison).
  v1: crash on any error                    -> the stream stops at the first error of any kind
  v2: retry forever                         -> one poison message blocks its partition forever
  v3: retry transient errors with backoff + jitter, send poison and exhausted messages to a DLQ
Then the bug is fixed and the DLQ is replayed.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title

rnd = random.Random(7)
msgs = []
for i in range(10_000):
    m = {"offset": i, "order_id": i, "amount": round(rnd.uniform(100, 1500), 2), "city": "Pune"}
    if rnd.random() < 0.005:
        m = {"offset": i, "payload": "{order_id: 12, amount: '12,50'"}          # malformed JSON from an old app
    msgs.append(m)
flaky = {m["offset"] for m in msgs if rnd.random() < 0.03}                    # these fail 1-3 times, then succeed
fail_counts = {o: rnd.randint(1, 3) for o in flaky}
fail_counts[next(iter(sorted(flaky)))] = 10                                    # one stays down longer than our retries


class Transient(Exception):
    pass


class Poison(Exception):
    pass


def process(m, attempts_so_far, parser_fixed=False):
    if "payload" in m:
        if not parser_fixed:
            raise Poison("cannot parse payload")
        return {"order_id": 12, "amount": 12.5}
    if attempts_so_far < fail_counts.get(m["offset"], 0):
        raise Transient("enrichment API 503")
    return {"order_id": m["order_id"], "amount": m["amount"]}


title("v1: crash on any error")
done = 0
try:
    for m in msgs:
        process(m, 0)
        done += 1
except Exception as e:
    print(f"  stopped at offset {done} after {done:,} messages: {type(e).__name__}: {e}")

title("v2: retry every error forever (capped here at 1,000 tries)")
done, stuck = 0, None
for m in msgs:
    tries = 0
    while True:
        try:
            process(m, tries)
            break
        except (Transient, Poison):
            tries += 1
            if tries >= 1000:
                stuck = m["offset"]
                break
    if stuck is not None:
        break
    done += 1
print(f"  blocked at offset {stuck} after {done:,} messages: a poison message never succeeds, and the")
print("  partition's consumer lag grows until someone notices. Freshness SLO gone (lesson 04).")

title("v3: classify, retry with exponential backoff + jitter, dead-letter the rest")
MAX_TRIES, BASE, CAP = 5, 0.2, 10.0
out, dlq, waited, retries = [], [], 0.0, 0
for m in msgs:
    tries = 0
    while True:
        try:
            out.append(process(m, tries))
            break
        except Poison as e:
            dlq.append({"msg": m, "error": str(e), "kind": "poison", "tries": tries + 1})
            break
        except Transient as e:
            tries += 1
            retries += 1
            if tries >= MAX_TRIES:
                dlq.append({"msg": m, "error": str(e), "kind": "exhausted", "tries": tries})
                break
            waited += rnd.uniform(0, min(CAP, BASE * 2 ** tries))      # 'full jitter' (simulated sleep)
kinds = {}
for d in dlq:
    kinds[d["kind"]] = kinds.get(d["kind"], 0) + 1
print(f"  processed {len(out):,}, retries {retries}, simulated backoff {waited:.0f} s total, DLQ {len(dlq)} {kinds}")
assert len(out) + len(dlq) == len(msgs)
print("  Every message is accounted for: processed + dead-lettered = input. The stream never stopped.")
print(f"  A DLQ record keeps the original message, the error and the attempt count, e.g.:\n  {json.dumps(dlq[0])}")

title("Fix the parser, replay the DLQ")
replayed, still = [], []
for d in dlq:
    try:
        replayed.append(process(d["msg"], 99, parser_fixed=True))
    except Exception as e:
        still.append((d, e))
print(f"  replayed {len(replayed)} of {len(dlq)}; still failing {len(still)}")
assert not still and len(out) + len(replayed) == len(msgs)
print("  Rules: alert on DLQ growth (it's an SLI), give the DLQ an owner, make the sink idempotent so a replay")
print("  can't double-count (lab 04), and keep DLQ records long enough to fix the bug and replay.")
