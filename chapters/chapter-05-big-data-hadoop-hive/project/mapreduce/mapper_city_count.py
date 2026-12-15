#!/usr/bin/env python3
"""MAP step: read order lines, write one "city<TAB>1" pair per order.

Works the way Hadoop Streaming expects: lines in on stdin, key<TAB>value out on stdout.
Columns are counted from the END of the row, so the same mapper works on
data/orders_sample.csv (11 columns) and on the generated files (10 columns).
"""
import sys

for line in sys.stdin:
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id":  # skip the header row and broken lines
        continue
    city = row[-8]
    print(f"{city}\t1")
