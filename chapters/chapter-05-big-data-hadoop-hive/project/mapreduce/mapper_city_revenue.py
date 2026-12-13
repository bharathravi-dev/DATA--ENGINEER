#!/usr/bin/env python3
"""MAP step: write "city<TAB>total_amount" for DELIVERED orders only."""
import sys

for line in sys.stdin:
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id":
        continue
    city, status, amount = row[-8], row[-3], row[-1]
    if status == "DELIVERED":
        print(f"{city}\t{amount}")
