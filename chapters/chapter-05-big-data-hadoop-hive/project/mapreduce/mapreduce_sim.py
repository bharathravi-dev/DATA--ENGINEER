#!/usr/bin/env python3
"""A tiny MapReduce engine in plain Python, so you can SEE each phase.

It does on one laptop what Hadoop does on many machines:

  1. SPLIT    cut the input into pieces (Hadoop: one piece per HDFS block)
  2. MAP      run the mapper on every piece; each emits (key, value) pairs
  3. COMBINE  (optional) pre-add pairs inside each piece to send less data
  4. SHUFFLE  move pairs so every value for one key ends up together, sorted by key
  5. REDUCE   run the reducer once per key

Usage (from the project folder):
    python3 mapreduce/mapreduce_sim.py data/orders_sample.csv --splits 3 --show
    python3 mapreduce/mapreduce_sim.py data/generated --job revenue --combiner
"""
import argparse
import os
import time
from collections import defaultdict


# ---------- the two jobs: a mapper and a reducer each ----------
def map_city_count(line):
    """Emit (city, 1) for every order."""
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id":
        return []
    return [(row[-8], 1)]


def map_city_revenue(line):
    """Emit (city, amount) for delivered orders."""
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id" or row[-3] != "DELIVERED":
        return []
    return [(row[-8], int(row[-1]))]


def reduce_sum(key, values):
    return key, sum(values)


JOBS = {"count": map_city_count, "revenue": map_city_revenue}


# ---------- the engine ----------
def read_lines(path):
    """A file, or every .csv under a folder (like an HDFS directory)."""
    if os.path.isfile(path):
        files = [path]
    else:
        files = sorted(os.path.join(d, f) for d, _, fs in os.walk(path) for f in fs if f.endswith(".csv"))
    lines = []
    for name in files:
        with open(name) as f:
            lines.extend(f)
    return lines, files


def split(lines, n):
    """Cut the lines into n roughly equal pieces."""
    size = max(1, -(-len(lines) // n))  # ceiling division
    return [lines[i:i + size] for i in range(0, len(lines), size)]


def main():
    p = argparse.ArgumentParser(description="See MapReduce's phases on FoodRun orders")
    p.add_argument("input", help="a CSV file or a folder of CSV files")
    p.add_argument("--job", choices=JOBS, default="count", help="count = orders per city, revenue = delivered revenue per city")
    p.add_argument("--splits", type=int, default=4, help="how many input pieces (= map tasks)")
    p.add_argument("--reducers", type=int, default=2, help="how many reduce tasks")
    p.add_argument("--combiner", action="store_true", help="pre-add inside each map task before the shuffle")
    p.add_argument("--show", action="store_true", help="print every pair (use only on the small sample)")
    a = p.parse_args()
    mapper = JOBS[a.job]
    t0 = time.time()

    lines, files = read_lines(a.input)
    pieces = split(lines, a.splits)
    print(f"1. SPLIT    {len(lines):,} lines from {len(files)} file(s) -> {len(pieces)} splits (map tasks)")

    # MAP (+ optional COMBINE), one "task" per split
    map_outputs = []
    for i, piece in enumerate(pieces):
        pairs = [kv for line in piece for kv in mapper(line)]
        if a.combiner:
            local = defaultdict(int)
            for k, v in pairs:
                local[k] += v
            pairs = sorted(local.items())
        map_outputs.append(pairs)
        if a.show:
            print(f"   map task {i}: {pairs}")
    sent = sum(len(o) for o in map_outputs)
    label = "2+3. MAP+COMBINE" if a.combiner else "2. MAP     "
    print(f"{label} emitted {sent:,} (key, value) pairs to send over the network")

    # SHUFFLE: a partitioner decides which reducer gets each key, then each
    # reducer's pairs are grouped and sorted by key.
    reducer_inputs = [defaultdict(list) for _ in range(a.reducers)]
    for pairs in map_outputs:
        for k, v in pairs:
            # Hadoop's default is hash(key) mod number_of_reducers. Python's own
            # hash() of a string changes between runs, so use a stable one here.
            r = sum(k.encode()) % a.reducers
            reducer_inputs[r][k].append(v)
    print(f"4. SHUFFLE  pairs grouped by key and sent to {a.reducers} reducer(s)")
    if a.show:
        for r, groups in enumerate(reducer_inputs):
            print(f"   reducer {r} receives: {dict(sorted(groups.items()))}")

    # REDUCE: once per key, inside each reducer
    print("5. REDUCE   final result:")
    results = []
    for r, groups in enumerate(reducer_inputs):
        for k in sorted(groups):
            results.append(reduce_sum(k, groups[k]) + (r,))
    for k, total, r in sorted(results):
        print(f"   {k:<10} {total:>12,}   (from reducer {r})")
    print(f"done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
