"""Lab 02: the DataStream API and how Flink runs a job.

1. Source -> filter -> map -> key_by(city) -> reduce: running revenue per city (placed orders)
2. Which parallel subtask handled each city (key groups: one key always goes to one subtask)
3. The execution plan: which operators Flink can chain together into one task
Runs on PyFlink's embedded mini-cluster (no Docker needed).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyflink.common import Types  # noqa: E402
from pyflink.datastream.functions import MapFunction, RuntimeContext  # noqa: E402

from common import make_events, stream_env  # noqa: E402

ROW3 = Types.TUPLE([Types.STRING(), Types.DOUBLE(), Types.INT()])


class TagSubtask(MapFunction):
    """Adds the index of the parallel subtask that processed the record."""
    def open(self, ctx: RuntimeContext):
        self.idx = ctx.get_index_of_this_subtask()

    def map(self, v):
        return v[0], v[1], v[2], self.idx


def build(env, events):
    src = env.from_collection([(e["city"], e["amount"], e["type"]) for e in events],
                              type_info=Types.TUPLE([Types.STRING(), Types.DOUBLE(), Types.STRING()]))
    return (src.filter(lambda e: e[2] == "placed")
               .map(lambda e: (e[0], e[1], 1), output_type=ROW3)
               .key_by(lambda e: e[0], key_type=Types.STRING())
               .reduce(lambda a, b: (a[0], a[1] + b[1], a[2] + b[2]))
               .map(TagSubtask(), output_type=Types.TUPLE([Types.STRING(), Types.DOUBLE(), Types.INT(), Types.INT()])))


def main(quiet: bool = False) -> dict:
    events = make_events()
    placed = [e for e in events if e["type"] == "placed"]
    env = stream_env(parallelism=2)
    out = list(build(env, events).execute_and_collect("lab02"))
    build(env, events).print()
    plan = json.loads(env.get_execution_plan())

    final, subtask, updates = {}, defaultdict(set), defaultdict(int)
    for city, rev, n, idx in out:
        final[city] = (rev, n)                     # reduce emits an updated total for every input record
        subtask[city].add(idx)
        updates[city] += 1
    expected = defaultdict(lambda: [0.0, 0])
    for e in placed:
        expected[e["city"]][0] += e["amount"]
        expected[e["city"]][1] += 1
    ok = all(abs(final[c][0] - expected[c][0]) < 0.01 and final[c][1] == expected[c][1] for c in expected)
    if not quiet:
        print(f"1) {len(events)} events in, {len(placed)} 'placed' kept; reduce emitted {len(out)} running totals "
              "(one per input record: a stream never 'finishes' a group)")
        for c in sorted(final):
            print(f"   {c:10s} final ₹{final[c][0]:>10,.2f} from {final[c][1]:3d} orders  ({updates[c]} updates)")
        distinct = len({e["order_id"] for e in placed})
        print(f"   matches Python: {ok}. But only {distinct} distinct orders: {len(placed) - distinct} 'placed' events were "
              "sent twice and counted twice (lab 04 removes them with keyed state)")
        print("2) key_by sends each key to exactly one subtask (parallelism 2):")
        for c in sorted(subtask):
            print(f"   {c:10s} -> subtask {sorted(subtask[c])}")
        print("3) execution plan, nodes and how data moves between them:")
        for node in plan["nodes"]:
            preds = node.get("predecessors", [])
            ship = ", ".join(p.get("ship_strategy", "?") for p in preds) or "-"
            print(f"   [{node['id']}] {node['contents'][:46]:46s} parallelism {node['parallelism']}  input: {ship}")
        print("   FORWARD edges can be chained into one task (no serialization); HASH edges (key_by) are network shuffles.")
    return {"ok": ok, "one_subtask_per_key": all(len(v) == 1 for v in subtask.values()), "updates": len(out)}


if __name__ == "__main__":
    r = main()
    sys.exit(0 if r["ok"] and r["one_subtask_per_key"] else 1)
