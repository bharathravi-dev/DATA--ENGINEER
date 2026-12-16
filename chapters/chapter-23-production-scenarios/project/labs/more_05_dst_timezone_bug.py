"""Scenario: FoodRun London's hourly dashboard shows a 25-hour day and a doubled 01:00 bar on 25 Oct 2026.
Cause: aggregating on local wall-clock time across a DST change. Fix: store UTC, convert for display."""
import pandas as pd

utc = pd.date_range("2026-10-24 23:00", "2026-10-25 23:59", freq="1min", tz="UTC")
orders = pd.DataFrame({"ts_utc": utc, "orders": 1})
orders["local"] = orders.ts_utc.dt.tz_convert("Europe/London")
orders["local_naive"] = orders.local.dt.tz_localize(None)                       # the bug: drop the offset

day = orders[orders.local_naive.dt.date == pd.Timestamp("2026-10-25").date()]
by_wall_hour = day.groupby(day.local_naive.dt.hour).orders.sum()
print("== Buggy: group by local wall-clock hour (offset dropped) ==")
print(f"hours in the day: {len(by_wall_hour)}, orders in the 01:00 bar: {by_wall_hour[1]} (others: {by_wall_hour[3]})")
print(f"total for 25 Oct: {day.orders.sum()} minutes of orders -> a 25-hour day")

print("\n== Fixed: bucket in UTC, label in local time with the offset ==")
b = day.groupby(day.ts_utc.dt.floor("h")).orders.sum().reset_index()
b["label"] = b.ts_utc.dt.tz_convert("Europe/London").dt.strftime("%H:%M %Z")
print(b[b.label.str.startswith(("00", "01", "02"))].to_string(index=False))
print("\nRules: store event time in UTC (TIMESTAMP WITH TIME ZONE / TIMESTAMP_LTZ); convert at the edge; define"
      " 'business day' explicitly (e.g. 05:00-05:00 local); test DST dates. India has no DST, but customers and"
      " partners abroad do, and servers in UTC shift IST reports by 5:30 if offsets are dropped.")
