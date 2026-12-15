#!/usr/bin/env python3
"""REDUCE step: add up the values for each key.

Hadoop (or `sort` on your laptop) delivers the pairs SORTED BY KEY, so all
lines for one city arrive next to each other. We keep a running total and
print it each time the key changes.
"""
import sys

current_key, total = None, 0
for line in sys.stdin:
    key, value = line.rstrip("\n").split("\t")
    if key != current_key:
        if current_key is not None:
            print(f"{current_key}\t{total}")
        current_key, total = key, 0
    total += int(value)

if current_key is not None:
    print(f"{current_key}\t{total}")
