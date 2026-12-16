# More Scenarios 05: The Daylight-Saving / Time-Zone Bug

> "London's hourly chart shows a 25-hour day and the 01:00 bar is double." Time bugs appear twice a year and on every report that mixes time zones.

**Lab:** [../project/labs/more_05_dst_timezone_bug.py](../project/labs/more_05_dst_timezone_bug.py) · output [../project/results/more/more_05_dst_timezone_bug.txt](../project/results/more/more_05_dst_timezone_bug.txt)

---

## 1. The reproduction
```
Buggy: hours in the day: 24, orders in the 01:00 bar: 120 (others: 60)
total for 25 Oct: 1500 minutes of orders -> a 25-hour day
Fixed (bucket in UTC, label with the offset):
2026-10-25 00:00:00+00:00      60 01:00 BST
2026-10-25 01:00:00+00:00      60 01:00 GMT
```
On 25 Oct 2026 UK clocks go back: 01:00–02:00 happens twice. Dropping the offset and grouping by wall-clock hour merges the two hours.

## 2. The answer
- **Clarify:** which reports, which zones, which dates? Is the "day" UTC, local, or a business day?
- **Contain:** annotate affected charts; don't rerun anything until the rule is agreed.
- **Diagnose:** find where offsets are dropped: `TIMESTAMP` without time zone columns, string parsing, `CAST(ts AS DATE)` in the server's zone, session time zone settings.
- **Fix:** store event time in UTC (or with offset); convert at the edge; group by UTC buckets and label locally, or define the business day explicitly.
- **Prevent:** tests on DST dates (spring forward: a missing hour; fall back: a repeated hour); one time-zone policy documented in the platform; session time zone pinned in jobs.

## 3. Follow-ups
- *"India has no DST, so we're safe?"* Servers and warehouses often run in UTC; dropping offsets shifts IST reports by 5:30 and moves orders after 18:30 IST into the next UTC day. Partners and customers abroad have DST.
- *"Daily totals per city across the world?"* Each city's local business day, computed from UTC with the city's zone.

## Check yourself
1. What happens on the spring-forward date?
2. Where do offsets usually get lost?
3. Why bucket in UTC and label locally?
