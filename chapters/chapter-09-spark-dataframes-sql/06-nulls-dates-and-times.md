# 06: NULLs, Dates and Times

> Two topics that cause more wrong numbers than any join: **NULL logic** (three-valued, so `!=` silently drops rows) and **time** (time zones, formats, week numbering). Both are covered by the same lab on the FoodRun orders.

## What you'll learn
- Finding NULLs per column in one pass
- `fillna`, `dropna`, `coalesce`, and the `dropna()` trap
- `=`, `!=`, `<=>` and `isNull` with NULLs
- Date/time functions you use weekly, time zones, parsing safely

**Lab:** [project/labs/lab_06_nulls_dates.py](project/labs/lab_06_nulls_dates.py) · output in [results/labs/lab_06_nulls_dates.txt](project/results/labs/lab_06_nulls_dates.txt)

---

## Part A: NULLs

### 1. Profile first
```python
cols = ["payment_method", "coupon", "total_amount"]
orders.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in cols]).show()
```
```
|payment_method|coupon|total_amount|
|           187|  8474|           0|
```
One job, one row, every column. Put this at the top of any exploration (and as a data-quality check later, Ch 20).

### 2. fillna, dropna, coalesce
```
rows                         : 10000
dropna() (any column NULL)   : 1497        <- !!
dropna(subset=payment_method): 9813
fillna -> payment mix        : {'UNKNOWN': 187, 'CASH': 1505, 'CARD': 2458, 'UPI': 5850}
```

`dropna()` with no arguments drops a row if **any** column is NULL. Coupon is NULL on 85% of orders (most people don't use one), so `dropna()` threw away 85% of the data. Always pass `subset=`.

```python
orders.dropna(subset=["payment_method"])                      # drop rows missing a REQUIRED field
orders.fillna({"payment_method": "UNKNOWN", "coupon": "NONE"}) # per-column defaults
orders.fillna(0, subset=["items"])
F.coalesce("coupon", F.lit("NO_COUPON"))                       # first non-NULL; works in any expression
F.coalesce("mobile", "home_phone", "office_phone")             # first available of several
```

`fillna` only fills columns whose type matches the value: `fillna(0)` touches numeric columns only, `fillna("x")` only strings.

**Should you fill at all?** Filling `UNKNOWN` makes reports group nicely. Filling a numeric NULL with 0 changes `avg` (lesson 03). In silver tables, keep NULL meaning "unknown" and fill in the gold/report layer where the meaning is decided.

### 3. Three-valued logic
```
| id| pay|eq_UPI|ne_UPI|null_safe_eq_null|isNull|
|  1|NULL|  NULL|  NULL|             true|  true|
|  2| UPI|  true| false|            false| false|

filter(pay != 'UPI') returns 0 rows (the NULL row is dropped!)
```

Any comparison with NULL is NULL, and `filter` keeps only `true`. So "all orders not paid by UPI" silently loses the orders with no payment method. Write what you mean:

```python
F.col("pay") != "UPI"                                     # excludes NULLs
(F.col("pay") != "UPI") | F.col("pay").isNull()           # includes NULLs
~F.col("pay").eqNullSafe("UPI")                           # same, null-safe (<=> in SQL)
```

`NOT IN` has the same trap and a worse one: `x NOT IN (1, 2, NULL)` is never true, so a subquery returning a single NULL makes a `NOT IN` filter return nothing. Use `left_anti` joins instead (lesson 04).

---

## Part B: Dates and times

### 4. The everyday functions
```python
orders.select("order_id", "order_ts",
    F.to_date("order_ts").alias("date"),
    F.date_format("order_ts", "EEE dd-MMM HH:mm").alias("pretty"),
    F.hour("order_ts").alias("hr"),
    F.dayofweek("order_ts").alias("dow"),
    F.date_trunc("hour", "order_ts").alias("hour_bucket"),
    F.from_utc_timestamp("order_ts", "Asia/Kolkata").alias("ist"))
```
```
|order_id|order_ts           |date      |pretty          |hr |dow|hour_bucket        |ist                |
|1       |2026-03-02 15:11:15|2026-03-02|Mon 02-Mar 15:11|15 |2  |2026-03-02 15:00:00|2026-03-02 20:41:15|
```

| Need | Function |
|---|---|
| Timestamp → date | `to_date(ts)` |
| String → date/timestamp | `to_date(s, "dd/MM/yyyy")`, `to_timestamp(s, "yyyy-MM-dd HH:mm:ss")` |
| Safe parse (NULL on bad input) | `try_to_timestamp(s)` (Spark 3.5+). There is **no** `try_to_date` in Spark 4.0 (checked): use `to_date(try_to_timestamp(s, fmt))` |
| Format | `date_format(ts, "yyyy-MM")` |
| Parts | `year`, `month`, `dayofmonth`, `hour`, `dayofweek` (**1 = Sunday**), `weekofyear` (ISO) |
| Truncate | `date_trunc("hour"/"day"/"week"/"month", ts)`, `trunc(date, "month")` |
| Arithmetic | `date_add`, `date_sub`, `add_months`, `datediff`, `months_between`, `last_day` |
| Now | `current_date()`, `current_timestamp()` (fixed for the whole query) |
| Epoch | `unix_timestamp(ts)`, `from_unixtime(n)`, `timestamp_seconds(n)` |

Date maths from the lab:
```
|    plus30|days|months|       eom|    parsed|bad_parse|
|2026-03-31|  30|   3.0|2026-02-28|2026-03-15|     NULL|
```

`dayofweek` returns 1 for Sunday, which surprises people expecting ISO (Monday = 1). The lab's weekday table shows it: `Sun 1, Mon 2, ... Sat 7`. If you need ISO (Monday = 1), use `extract(DAYOFWEEK_ISO FROM d)` in SQL (checked on Spark 4.0: 1 March 2026, a Sunday, gives 7) or `(dayofweek(d) + 5) % 7 + 1`. The old `date_format(d, "u")` pattern now raises an error.

### 5. Time zones: the rule
Spark's `TIMESTAMP` is an **instant** (stored as microseconds since 1970 UTC). It's *displayed* in `spark.sql.session.timeZone`. The labs set it to `UTC` so everyone sees the same output. On your laptop the default is your OS zone, so the same data prints differently.

Rules that save pain:
1. **Store in UTC.** Set `spark.sql.session.timeZone=UTC` on every cluster and job.
2. **Convert at the edge.** `from_utc_timestamp(ts, "Asia/Kolkata")` for an IST report; `to_utc_timestamp(local, "Asia/Kolkata")` when a source sends local times.
3. **Derive `order_date` deliberately.** An order at 20:00 UTC on 2 March is 01:30 IST on 3 March. Which day does finance count it in? Decide once, and partition on that column.
4. Spark 3.4+ also has `TIMESTAMP_NTZ` (no time zone): a wall-clock value that never shifts. Good for "the restaurant opens at 09:00 local".

---

## Try it
1. Count orders with no payment method per city. Then count "non-UPI" orders both ways (with and without NULLs).
2. Add `order_date_ist` and count orders per IST date. Which UTC dates lose or gain orders?
3. Parse `"2026-03-07T21:15:00+05:30"` into a timestamp. What does `show()` print with session time zone UTC?

## Key takeaways
- Profile NULLs per column in one `select`.
- `dropna()` without `subset` can delete most of your data.
- `!=` and `NOT IN` silently drop NULLs; use `isNull`, `eqNullSafe` or anti joins.
- `dayofweek`: Sunday = 1. Timestamps are instants; store UTC, convert at the edge.

Next: [07: Window functions](07-window-functions.md)
