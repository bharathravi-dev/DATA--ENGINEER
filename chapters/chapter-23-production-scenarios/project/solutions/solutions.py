"""Checked solutions for selected Chapter 23 exercises (2, 5, 8, 13, 17). Pure Python + DuckDB, runs in seconds.
Run: python solutions/solutions.py"""
import math
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import title  # noqa: E402

# ---- Exercise 2: idempotent append with a batch ledger ----
title("exercise 2: append guarded by a ledger of loaded batch ids")
con = duckdb.connect()
con.execute("CREATE TABLE orders (order_id INT, batch_id TEXT)")
con.execute("CREATE TABLE _ledger (batch_id TEXT PRIMARY KEY, loaded_at TIMESTAMP DEFAULT now())")


def load(batch_id, ids):
    con.execute("BEGIN")
    if con.execute("SELECT count(*) FROM _ledger WHERE batch_id = ?", [batch_id]).fetchone()[0]:
        con.execute("ROLLBACK")
        return "skipped (already loaded)"
    con.executemany("INSERT INTO orders VALUES (?, ?)", [(i, batch_id) for i in ids])
    con.execute("INSERT INTO _ledger (batch_id) VALUES (?)", [batch_id])
    con.execute("COMMIT")                                  # data and ledger in ONE transaction
    return "loaded"


print("  ", load("2026-03-05#1", range(100)), "|", load("2026-03-05#1", range(100)), "|", load("2026-03-05#2", range(100, 150)))
assert con.execute("SELECT count(*) FROM orders").fetchone()[0] == 150
print("  Same idea as Delta's txnAppId/txnVersion and Kafka transactional ids: the write and its 'done' marker commit together.")

# ---- Exercise 5: which partitions does a late batch force us to recompute? ----
title("exercise 5: affected partitions from an ingest log")
con.execute("""CREATE TABLE ingest_log AS SELECT * FROM (VALUES
  ('2026-03-05', '2026-03-05', 59000), ('2026-03-05', '2026-03-04', 1200), ('2026-03-05', '2026-03-02', 40),
  ('2026-03-06', '2026-03-06', 60500), ('2026-03-06', '2026-03-05', 900)) t(ingest_date, event_date, rows)""")


def affected(ingest_date, lateness_days=7):
    return [r[0] for r in con.execute("""SELECT event_date FROM ingest_log WHERE ingest_date = ?
        AND event_date::DATE >= ?::DATE - ? ORDER BY 1""", [ingest_date, ingest_date, lateness_days]).fetchall()]


print("   ingest 03-05 ->", affected("2026-03-05"), "; with a 2-day lateness policy ->", affected("2026-03-05", 2))
assert affected("2026-03-05", 2) == ["2026-03-04", "2026-03-05"]
print("  Rows older than the policy (03-02 here) go to a late table and a scheduled restatement instead.")

# ---- Exercise 8: plan backfill chunks ----
title("exercise 8: backfill planner (skip done, newest first, bounded batches)")


def plan(months, done, newest_first=True, batch=3):
    todo = [m for m in sorted(months, reverse=newest_first) if m not in done]
    return [todo[i:i + batch] for i in range(0, len(todo), batch)]


months = [f"2025-{m:02d}" for m in range(1, 13)]
p = plan(months, done={"2025-12", "2025-11"})
print("  ", p)
assert p[0] == ["2025-10", "2025-09", "2025-08"] and sum(len(b) for b in p) == 10

# ---- Exercise 13: how many files should a write produce? ----
title("exercise 13: output partitions for a target file size")


def n_files(rows, bytes_per_row_compressed, target_mb=256):
    return max(1, math.ceil(rows * bytes_per_row_compressed / (target_mb * 1e6)))


cases = [(50_000_000, 60), (2_000_000, 60), (1_000_000_000, 125)]
for rows, b in cases:
    print(f"   {rows:>13,} rows x {b} B -> repartition({n_files(rows, b)})")
assert [n_files(r, b) for r, b in cases] == [12, 1, 489]
print("  Measure bytes/row from an existing partition (DESCRIBE DETAIL sizeInBytes / rows) instead of guessing.")

# ---- Exercise 17: reconcile a dashboard number with its source per day ----
title("exercise 17: a reconciliation check that would have caught lab 12's bug")
con.execute("""CREATE TABLE src AS SELECT * FROM (VALUES ('2026-03-05', 3038232), ('2026-03-06', 3041530), ('2026-03-07', 3062818)) t(d, rev)""")
con.execute("""CREATE TABLE gold AS SELECT * FROM (VALUES ('2026-03-05', 3727752), ('2026-03-06', 3041964), ('2026-03-07', 2372864)) t(d, rev)""")
bad = con.execute("""SELECT d, s.rev, g.rev, round(100.0 * (g.rev - s.rev) / s.rev, 1) pct FROM src s JOIN gold g USING (d)
                     WHERE abs(g.rev - s.rev) > 0.001 * s.rev ORDER BY d""").fetchall()
tot = con.execute("SELECT (SELECT sum(rev) FROM src), (SELECT sum(rev) FROM gold)").fetchone()
print("   days off by more than 0.1%:", bad)
print(f"   totals: source {tot[0]:,} vs gold {tot[1]:,}: identical, so a total-only check would miss it completely")
assert len(bad) == 2 and tot[0] == tot[1]
print("\nall checked solutions passed")
