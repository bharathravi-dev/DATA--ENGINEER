"""Lab for lesson 10: broadcast variables and accumulators.

Prints:
  1. enriching orders with a restaurant lookup: plain closure vs broadcast variable
  2. an accumulator counting bad rows
  3. the accumulator trap: an uncached RDD used by two actions counts twice
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import RESTAURANTS, get_spark, make_orders

spark = get_spark("lab10", ui=False)
sc = spark.sparkContext
orders = sc.parallelize(make_orders(100_000), 8)

print("== 1. Broadcast a lookup table ==")
lookup = {k: v[0] for k, v in RESTAURANTS.items()}
b_lookup = sc.broadcast(lookup)
named = orders.map(lambda r: (b_lookup.value[r[4]], r[9]))
print("    first 3:", named.take(3))
print("    revenue by restaurant:", sorted(named.reduceByKey(lambda a, b: a + b).collect(), key=lambda kv: -kv[1])[:3])
print("    (a plain closure would ship `lookup` inside EVERY task; broadcast ships it once per executor)")

print()
print("== 2. Accumulator for bad rows ==")
bad = sc.accumulator(0)


def parse(line):
    parts = line.split(",")
    try:
        return [(int(parts[0]), int(parts[1]))]
    except ValueError:
        bad.add(1)
        return []


raw = sc.parallelize(["1,100", "2,abc", "3,250", "x,10", "5,75"] * 1000, 4)
good = raw.flatMap(parse)
print("    good rows:", good.count(), "| bad rows counted by accumulator:", bad.value)

print()
print("== 3. The trap: two actions, no cache ==")
bad2 = sc.accumulator(0)


def parse2(line):
    parts = line.split(",")
    try:
        return [(int(parts[0]), int(parts[1]))]
    except ValueError:
        bad2.add(1)
        return []


good2 = raw.flatMap(parse2)
good2.count()
good2.count()
print("    after 2 actions without cache: bad2 = %d (expected 2000: counted twice)" % bad2.value)
bad3 = sc.accumulator(0)


def parse3(line):
    parts = line.split(",")
    try:
        return [(int(parts[0]), int(parts[1]))]
    except ValueError:
        bad3.add(1)
        return []


good3 = raw.flatMap(parse3).cache()
good3.count()
good3.count()
print("    after 2 actions WITH cache   : bad3 = %d" % bad3.value)
spark.stop()
