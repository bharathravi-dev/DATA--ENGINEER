"""Lab 07: snapshots = SCD type 2 history of a source table that only keeps the current state."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import dbt, ingest, q, reset  # noqa: E402

reset()
dbt("seed")
dbt("snapshot", show=["OK snapshotted"])
show = "select id, name, city, dbt_valid_from, dbt_valid_to from snapshots.restaurants_snapshot where id in (5, 31) order by id, dbt_valid_from"
print("== after the first snapshot ==")
for r in q(show):
    print("   ", r)
print("\n== day 2: the source table is UPDATED in place (restaurant 5 moves to Hyderabad) and restaurant 31 opens ==")
ingest("day2")
print("    raw.restaurants now:", q("select id, city, updated_at from raw.restaurants where id in (5, 31) order by id"))
dbt("snapshot", show=["OK snapshotted"])
print("== after the second snapshot ==")
for r in q(show):
    print("   ", r)
print("\n    The old row got dbt_valid_to; a new current row (dbt_valid_to NULL) was added. History the source no longer has.")
dbt("run", "--select", "dim_restaurants")
print("    dim_restaurants (current rows only):", q("select restaurant_id, city from marts.dim_restaurants where restaurant_id in (5, 31) order by 1"))
print("    point-in-time query: where was restaurant 5 on 2026-03-03?",
      q("""select city from snapshots.restaurants_snapshot where id = 5 and dbt_valid_from <= '2026-03-03'
           and (dbt_valid_to > '2026-03-03' or dbt_valid_to is null)"""))
