"""Chapter 17 mini project: FoodRun's dbt warehouse, end to end, checked against an independent Python calculation.

  1. day 1 sync  -> dbt build (seeds, snapshot, models, tests)
  2. day 2 sync  -> dbt snapshot + dbt build: incremental fct_orders picks up new orders AND refunds, the restaurant
                    that moved city gets an SCD2 history row
  3. verify      -> mart_city_daily_revenue equals revenue computed in plain Python from raw rows
  4. bad sync    -> dbt build fails on the quality tests and the bad rows are queryable in test_failures
  5. rerun       -> a second dbt build with no new data changes nothing (idempotent)

Run:  python mini_project.py      (about a minute; writes results/mini_project.txt via run_local.sh)
"""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from common import dbt, ingest, q, reset



def python_truth():
    """Delivered revenue per (date, restaurant city at the time of the order), computed without dbt.
    The only city change in the data: restaurant 5 moved Pune -> Hyderabad at 2026-03-05 09:00 (see ingest.py)."""
    city = dict(q("select id, city from raw.restaurants"))
    moved_at = datetime(2026, 3, 5, 9, 0)
    tot = defaultdict(lambda: Decimal("0"))
    for t, rid, cents, status in q("select ordered_at, restaurant_id, amount_cents, lower(status) from raw.orders"):
        c = "Pune" if rid == 5 and t < moved_at else city.get(rid)
        if status == "delivered" and cents > 0:
            tot[(t.date(), c)] += Decimal(cents) / 100
    return {k: round(v, 2) for k, v in tot.items()}


def mart():
    return {(d, c): Decimal(str(r)) for d, c, r in q("select order_date, city, revenue from marts.mart_city_daily_revenue")}


def summary(out):
    return [l for l in out if l.startswith("Done.")]


print("== 1. day 1 sync + dbt build ==")
reset()
out, rc = dbt("build")
print("   ", *summary(out))
print("    fct_orders rows:", q("select count(*) from marts.fct_orders")[0][0])

print("\n== 2. day 2 sync + snapshot + build ==")
ingest("day2")
out, rc = dbt("build")
print("   ", *summary(out))
print("    fct_orders rows:", q("select count(*) from marts.fct_orders")[0][0], "| source rows:", q("select count(*) from raw.orders")[0][0])
print("    refunded in fct_orders:", q("select count(*) from marts.fct_orders where status = 'refunded'")[0][0])
for row in q("""select id, city, dbt_valid_from, dbt_valid_to from snapshots.restaurants_snapshot where id = 5 order by dbt_valid_from"""):
    print("    snapshot restaurant 5:", row)

print("\n== 3. verify the mart against Python ==")
truth, got = python_truth(), mart()
diff = {k: (truth.get(k), got.get(k)) for k in set(truth) | set(got) if truth.get(k) != got.get(k)}
print(f"    cells: truth {len(truth)}, mart {len(got)}, mismatches {len(diff)}")
print(f"    total revenue: truth {sum(truth.values()):,.2f}  mart {sum(got.values()):,.2f}")
assert not diff, list(diff.items())[:5]
print("    MATCH")

print("\n== 3b. incremental vs full refresh give the same mart (thanks to the point-in-time join) ==")
inc = mart()
dbt("run", "--select", "fct_orders+", "--full-refresh", "--exclude", "test_type:data")
print("    identical:", inc == mart())
assert inc == mart()

print("\n== 4. bad sync: tests must catch it ==")
ingest("bad")
out, rc = dbt("build", check=False)
print("    dbt build exit code:", rc, "(non-zero = the orchestrator stops downstream tasks)")
for l in out:
    if "Failure in test" in l or l.startswith("Done."):
        print("   ", l.strip()[:110])
for t, in q("select table_name from information_schema.tables where table_schema = 'test_failures' order by 1"):
    n = q(f'select count(*) from test_failures."{t}"')[0][0]
    if n:
        print(f"    test_failures.{t}: {n} row(s)")
assert rc != 0

print("\n== 5. remove the bad rows (fix at source), rebuild, then rebuild again: nothing changes ==")
import duckdb  # noqa: E402
from common import DB  # noqa: E402
con = duckdb.connect(str(DB)); con.execute("delete from raw.orders where id >= 900000"); con.close()
dbt("build", "--full-refresh")
before = q("select count(*), round(sum(revenue), 2) from marts.mart_city_daily_revenue")[0]
out, rc = dbt("build")
after = q("select count(*), round(sum(revenue), 2) from marts.mart_city_daily_revenue")[0]
print("    after rebuild:", before, "| after second build:", after, "| identical:", before == after)
assert before == after and rc == 0
assert mart() == python_truth()
print("\nMINI PROJECT PASSED")
