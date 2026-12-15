"""Lab for lesson 03: look INSIDE a Parquet file.

Prints:
  1. the file's footer: row groups, columns, sizes
  2. per-column details for row group 0: encodings, compression, min/max stats
  3. dictionary encoding: a low-cardinality column vs a high-cardinality one
  4. min/max stats on unsorted vs sorted data, and which row groups a filter can skip
No Spark needed: pyarrow only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pyarrow as pa
import pyarrow.parquet as pq

from common import fresh_dir, human, make_orders

N = 200_000
ROW_GROUP = 50_000
out = fresh_dir("lab03")
table = pa.Table.from_pylist(make_orders(N))

# ---------------------------------------------------------------- 1. footer
path = os.path.join(out, "orders.parquet")
# row_group_size = rows per row group. Small on purpose, so 200,000 rows give 4 groups.
pq.write_table(table, path, row_group_size=ROW_GROUP)

pf = pq.ParquetFile(path)
meta = pf.metadata
print("== 1. The footer (metadata at the END of the file) ==")
print("file size        :", human(os.path.getsize(path)))
print("rows             :", format(meta.num_rows, ","))
print("row groups       :", meta.num_row_groups)
print("columns          :", meta.num_columns)
print("footer size      :", human(meta.serialized_size))
print("created by       :", meta.created_by)
print()
print("%-10s %10s %14s" % ("row group", "rows", "compressed"))
for i in range(meta.num_row_groups):
    rg = meta.row_group(i)
    comp = sum(rg.column(c).total_compressed_size for c in range(rg.num_columns))
    print("%-10d %10s %14s" % (i, format(rg.num_rows, ","), human(comp)))
print()

# ---------------------------------------------------------------- 2. column chunks
print("== 2. Column chunks in row group 0 ==")
print("%-15s %-10s %-7s %10s %10s  %-26s %s" % (
    "column", "type", "codec", "raw", "on disk", "encodings", "min .. max"))
rg = meta.row_group(0)
for c in range(rg.num_columns):
    col = rg.column(c)
    st = col.statistics
    mm = "%s .. %s" % (st.min, st.max) if st is not None and st.has_min_max else "-"
    print("%-15s %-10s %-7s %10s %10s  %-26s %s" % (
        col.path_in_schema, col.physical_type, col.compression,
        human(col.total_uncompressed_size), human(col.total_compressed_size),
        ",".join(col.encodings), mm))
print()

# ---------------------------------------------------------------- 3. dictionary
print("== 3. Dictionary encoding: few distinct values vs many ==")
for name in ["city", "status", "customer_id", "order_id"]:
    distinct = len(set(table.column(name).to_pylist()))
    idx = meta.schema.names.index(name)
    raw = sum(meta.row_group(i).column(idx).total_uncompressed_size for i in range(meta.num_row_groups))
    disk = sum(meta.row_group(i).column(idx).total_compressed_size for i in range(meta.num_row_groups))
    has_dict = meta.row_group(0).column(idx).has_dictionary_page
    print("%-12s distinct=%-8s dictionary page=%-5s raw=%-9s on disk=%s" % (
        name, format(distinct, ","), has_dict, human(raw), human(disk)))

# Same column with dictionary encoding turned OFF, to see what it saves.
plain_path = os.path.join(out, "city_no_dict.parquet")
dict_path = os.path.join(out, "city_dict.parquet")
pq.write_table(table.select(["city"]), plain_path, use_dictionary=False, compression="none")
pq.write_table(table.select(["city"]), dict_path, use_dictionary=True, compression="none")
print("city column alone, no compression: plain=%s  with dictionary=%s" % (
    human(os.path.getsize(plain_path)), human(os.path.getsize(dict_path))))
print()

# ---------------------------------------------------------------- 4. min/max and skipping
print("== 4. Min/max stats: unsorted vs sorted, for WHERE total_amount > 1000 ==")


def stats_report(p, column, test):
    m = pq.ParquetFile(p).metadata
    idx = m.schema.names.index(column)
    skipped = 0
    for i in range(m.num_row_groups):
        st = m.row_group(i).column(idx).statistics
        can_skip = not test(st.min, st.max)
        skipped += can_skip
        print("    row group %d: min=%-6s max=%-6s -> %s" % (
            i, st.min, st.max, "SKIP (no row can match)" if can_skip else "must read"))
    print("    => %d of %d row groups skipped" % (skipped, m.num_row_groups))


matches = sum(1 for v in table.column("total_amount").to_pylist() if v > 1000)
print("rows that really match: %s of %s" % (format(matches, ","), format(N, ",")))

print("  UNSORTED file (orders in time order):")
stats_report(path, "total_amount", lambda lo, hi: hi > 1000)

sorted_path = os.path.join(out, "orders_sorted.parquet")
pq.write_table(table.sort_by("total_amount"), sorted_path, row_group_size=ROW_GROUP)
print("  SORTED by total_amount:")
stats_report(sorted_path, "total_amount", lambda lo, hi: hi > 1000)

# pyarrow uses the same stats when you pass a filter.
got = pq.read_table(sorted_path, filters=[("total_amount", ">", 1000)])
print("  pyarrow read with filter -> %s rows (same answer, fewer bytes read)" % format(got.num_rows, ","))
