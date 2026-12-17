"""Lab for lesson 08: RDDs, partitions and lineage.

Prints:
  1. parallelize into 4 partitions and look inside each with glom()
  2. map / filter / flatMap on order notes
  3. textFile: one partition per file block / split
  4. the lineage (toDebugString) of a small pipeline
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import WORK, get_spark

spark = get_spark("lab08", ui=False)
sc = spark.sparkContext

print("== 1. parallelize + glom ==")
rdd = sc.parallelize(range(1, 13), 4)
print("    partitions:", rdd.getNumPartitions())
for i, part in enumerate(rdd.glom().collect()):
    print("    partition %d: %s" % (i, part))

print()
print("== 2. map, filter, flatMap ==")
notes = sc.parallelize([
    "extra spicy no onion",
    "leave at door",
    "no onion",
    "ring bell twice extra napkins",
], 2)
print("    map(len)             :", notes.map(len).collect())
print("    filter('onion')      :", notes.filter(lambda s: "onion" in s).collect())
words = notes.flatMap(lambda s: s.split())
print("    flatMap(split) count :", words.count(), "words from", notes.count(), "notes")
print("    word counts          :", sorted(words.map(lambda w: (w, 1)).reduceByKey(lambda a, b: a + b).collect(),
                                         key=lambda kv: (-kv[1], kv[0]))[:5])

print()
print("== 3. textFile ==")
os.makedirs(WORK, exist_ok=True)
path = os.path.join(WORK, "lab08_notes.txt")
with open(path, "w") as f:
    for i in range(100_000):
        f.write("order %d note: no onion please\n" % i)
lines = sc.textFile(path)
print("    file size: %.1f MB, partitions: %d (minPartitions default = %d)" % (
    os.path.getsize(path) / 1e6, lines.getNumPartitions(), sc.defaultMinPartitions))
print("    textFile(path, 8) partitions:", sc.textFile(path, 8).getNumPartitions())

print()
print("== 4. Lineage ==")
pipeline = lines.map(lambda l: l.split()).filter(lambda p: int(p[1]) % 2 == 0).map(lambda p: (p[1][-1], 1)) \
    .reduceByKey(lambda a, b: a + b)
print(pipeline.toDebugString().decode())
print("    result:", sorted(pipeline.collect()))
spark.stop()
