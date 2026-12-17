"""Lab 02: how the big cloud warehouses charge, worked through for one FoodRun workload.

The three pricing models you meet in practice:
  * compute-time:    Snowflake virtual warehouses (credits per hour by size, billed per second, 60 s minimum),
                     Redshift provisioned / Synapse dedicated (node-hours), Fabric capacity (CU-hours)
  * bytes scanned:   BigQuery on-demand (USD per TiB read by the query, after partition/cluster pruning)
  * reserved slots:  BigQuery editions (slot-hours), Redshift Serverless (RPU-hours)

⚠️ VERIFY: every price below is a list-price ASSUMPTION for illustration (they change and differ by region and
edition). Check the vendors' pricing pages before using any number in a real estimate. The point of the lab is the
SHAPE of the cost: what grows it and which design choices shrink it.
"""

# ---------------- the workload ----------------
TABLE_TIB = 2.0                 # fct_orders: ~2 TiB compressed
DASHBOARD_QUERIES_PER_DAY = 4000
NIGHTLY_ELT_HOURS = 1.5

# ---------------- assumed prices (⚠️ VERIFY) ----------------
SNOWFLAKE_USD_PER_CREDIT = 3.00             # Enterprise edition, varies by region
SNOWFLAKE_CREDITS_PER_HOUR = {"XS": 1, "S": 2, "M": 4, "L": 8, "XL": 16}
BQ_ON_DEMAND_USD_PER_TIB = 6.25
BQ_SLOT_HOUR_USD = 0.06                     # Enterprise edition pay-as-you-go
DAYS = 30


def snowflake(size_elt, size_bi, bi_hours_per_day):
    elt = SNOWFLAKE_CREDITS_PER_HOUR[size_elt] * NIGHTLY_ELT_HOURS
    bi = SNOWFLAKE_CREDITS_PER_HOUR[size_bi] * bi_hours_per_day
    return (elt + bi) * SNOWFLAKE_USD_PER_CREDIT * DAYS


def bigquery_on_demand(fraction_scanned_per_query, elt_tib_per_day):
    tib = DASHBOARD_QUERIES_PER_DAY * TABLE_TIB * fraction_scanned_per_query + elt_tib_per_day
    return tib * BQ_ON_DEMAND_USD_PER_TIB * DAYS


def bigquery_slots(slots, hours_per_day):
    return slots * hours_per_day * BQ_SLOT_HOUR_USD * DAYS


print("== Snowflake: you pay while a warehouse is RUNNING, not per query ==")
for desc, args in [("ELT on M, BI warehouse S running 12 h/day", ("M", "S", 12)),
                   ("same, BI warehouse auto-suspends after 60 s idle -> ~4 busy h/day", ("M", "S", 4)),
                   ("oversized: ELT on XL, BI on L 12 h/day", ("XL", "L", 12))]:
    print(f"    {desc:68s} USD {snowflake(*args):>9,.0f} / month")

print("\n== BigQuery on-demand: you pay for BYTES READ, so table design is the cost lever ==")
for desc, frac in [("dashboards scan the whole table (no partition filter)", 1.0),
                   ("partitioned by order_date, dashboards read the last 7 of ~700 days", 7 / 700),
                   ("... and clustered by city, dashboards filter one of 8 cities", 7 / 700 / 8)]:
    print(f"    {desc:68s} USD {bigquery_on_demand(frac, TABLE_TIB * 0.01):>9,.0f} / month")

print("\n== BigQuery editions: you pay for SLOT capacity, so a predictable bill ==")
for desc, args in [("100 slots baseline, 24 h", (100, 24)), ("autoscale: 100 slots for 10 busy hours", (100, 10))]:
    print(f"    {desc:68s} USD {bigquery_slots(*args):>9,.0f} / month")

print("""
Takeaways an architect should be able to say out loud:
  * On-demand bytes pricing punishes full scans: partition + cluster first, require partition filters
    (BigQuery: require_partition_filter = true), never SELECT * on wide fact tables.
  * Compute-time pricing punishes idle compute: auto-suspend, right-size, separate ELT and BI warehouses so
    one cannot starve the other, and use resource monitors / budgets.
  * When query volume is high and steady, reserved capacity (slots, reserved nodes) beats on-demand.
  * Storage is usually the small line item; compute is the big one.""")
