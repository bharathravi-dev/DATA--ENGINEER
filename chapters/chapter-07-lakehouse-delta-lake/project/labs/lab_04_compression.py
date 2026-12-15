"""Lab for lesson 04: the same Parquet data with each compression codec.

Prints the file size, write time and read time for none / snappy / lz4 / gzip / zstd.
Times depend on your machine; the SIZES are what to compare.
No Spark needed: pyarrow only.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pyarrow as pa
import pyarrow.parquet as pq

from common import fresh_dir, human, make_orders

N = 1_000_000
out = fresh_dir("lab04")
table = pa.Table.from_pylist(make_orders(N))


def best_of(n, fn):
    best = None
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        took = time.perf_counter() - t0
        best = took if best is None else min(best, took)
    return best


print("== Parquet, %s orders, one file per codec ==" % format(N, ","))
print("(times are best of 3 on this machine; yours will differ)")
print("%-8s %10s %8s %10s %10s" % ("codec", "size", "vs none", "write s", "read s"))
base = None
for codec in ["none", "snappy", "lz4", "gzip", "zstd"]:
    p = os.path.join(out, "orders_%s.parquet" % codec)
    w = best_of(3, lambda: pq.write_table(table, p, compression=codec))
    r = best_of(3, lambda: pq.read_table(p))
    size = os.path.getsize(p)
    base = base or size
    print("%-8s %10s %7.0f%% %10.3f %10.3f" % (codec, human(size), 100.0 * size / base, w, r))
print()

print("== zstd has levels: higher = smaller but slower to write ==")
print("%-8s %10s %10s" % ("level", "size", "write s"))
for level in [1, 3, 9, 19]:
    p = os.path.join(out, "orders_zstd_%d.parquet" % level)
    w = best_of(3, lambda: pq.write_table(table, p, compression="zstd", compression_level=level))
    print("%-8d %10s %10.3f" % (level, human(os.path.getsize(p)), w))
