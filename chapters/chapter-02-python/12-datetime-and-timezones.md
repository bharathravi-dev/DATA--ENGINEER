# 12: Dates, Times & Time Zones

## What you'll learn
- `date`, `time`, `datetime`, `timedelta`
- Parsing (`strptime`, `fromisoformat`) and formatting (`strftime`, `isoformat`)
- Handling several input date formats, and rejecting invalid dates
- Date arithmetic: adding days, month boundaries, date ranges for backfills
- ⭐ Time zones: naive vs aware datetimes, UTC, `zoneinfo`, IST
- Unix epoch timestamps
- Common data engineering date patterns (partition paths, watermarks, business days)

---

## 1. The core types

```python
>>> from datetime import date, time, datetime, timedelta, timezone
>>> date(2026, 3, 1)
datetime.date(2026, 3, 1)
>>> datetime(2026, 3, 1, 10, 30)
datetime.datetime(2026, 3, 1, 10, 30)
>>> d = date(2026, 3, 1)
>>> d.year, d.month, d.day, d.weekday(), d.isoweekday()      # weekday(): Monday = 0; isoweekday(): Monday = 1
(2026, 3, 1, 6, 7)
>>> d.strftime("%A")
'Sunday'
>>> date.today()                                              # today's date (different every day)
datetime.date(...)
```
| Type | Holds | Example |
|---|---|---|
| `date` | year, month, day | order date, partition date |
| `time` | hour, minute, second, microsecond | store opening time |
| `datetime` | date + time (+ optional tzinfo) | event timestamps |
| `timedelta` | a duration | 7 days, 90 minutes |

---

## 2. Parsing strings → datetime

```python
>>> date.fromisoformat("2026-03-01")                         # the fastest path for ISO format
datetime.date(2026, 3, 1)
>>> datetime.fromisoformat("2026-03-01T10:52:00+05:30")
datetime.datetime(2026, 3, 1, 10, 52, tzinfo=datetime.timezone(datetime.timedelta(seconds=19800)))
>>> datetime.fromisoformat("2026-03-01T10:52:00Z")           # "Z" (UTC) is accepted in 3.11+
datetime.datetime(2026, 3, 1, 10, 52, tzinfo=datetime.timezone.utc)
>>> datetime.strptime("25/03/2026", "%d/%m/%Y")              # strptime = string PARSE time
datetime.datetime(2026, 3, 25, 0, 0)
>>> datetime.strptime("Mar 1, 2026 10:52 PM", "%b %d, %Y %I:%M %p")
datetime.datetime(2026, 3, 1, 22, 52)
```

### Format codes
| Code | Meaning | Example |
|---|---|---|
| `%Y` / `%y` | 4-digit / 2-digit year | 2026 / 26 |
| `%m` | month, 01–12 | 03 |
| `%d` | day, 01–31 | 01 |
| `%H` / `%I` | hour, 00–23 / 01–12 | 22 / 10 |
| `%M` | **minute** | 52 |
| `%S` | second | 00 |
| `%p` | AM / PM | PM |
| `%b` / `%B` | Mar / March | |
| `%a` / `%A` | Sun / Sunday | |
| `%j` | day of the year | 060 |
| `%z` | UTC offset | +0530 |
| `%f` | microseconds | 000123 |

⚠️ Python uses `%m` for month and `%M` for minute. Spark/Java uses `MM` = month and `mm` = minute. Mixing them up gives silently wrong dates.

### Invalid dates raise ValueError
```python
>>> date.fromisoformat("2026-02-30")
Traceback (most recent call last):
  ...
ValueError: day is out of range for month
>>> datetime.strptime("2026-13-01", "%Y-%m-%d")
Traceback (most recent call last):
  ...
ValueError: time data '2026-13-01' does not match format '%Y-%m-%d'
```
(A regex like `\d{4}-\d{2}-\d{2}` accepts `2026-02-30`. Real parsing catches it.)

### ⭐ Accepting several known formats
```python
>>> def parse_date(raw, formats=("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y")):
...     raw = raw.strip()
...     for fmt in formats:
...         try:
...             return datetime.strptime(raw, fmt).date()
...         except ValueError:
...             continue
...     raise ValueError(f"unrecognised date: {raw!r}")
...
>>> parse_date("2026-03-25"), parse_date("25/03/2026"), parse_date("25-Mar-2026")
(datetime.date(2026, 3, 25), datetime.date(2026, 3, 25), datetime.date(2026, 3, 25))
>>> parse_date("03/25/2026")
Traceback (most recent call last):
  ...
ValueError: unrecognised date: '03/25/2026'
```
⚠️ **Ambiguity:** `"03/04/2026"` is 3 April (India/UK) or 4 March (US). **Agree on a format with the source system**, and don't guess. (The order of the formats in the list is a business decision.)

---

## 3. Formatting datetime → string

```python
>>> ts = datetime(2026, 3, 1, 10, 52, 7)
>>> ts.isoformat()
'2026-03-01T10:52:07'
>>> ts.strftime("%Y-%m-%d %H:%M:%S")                 # strftime = string FORMAT time
'2026-03-01 10:52:07'
>>> ts.strftime("%d-%b-%Y"), ts.strftime("%Y%m%d")   # display format; a compact key for file names
('01-Mar-2026', '20260301')
>>> f"{ts:%Y/%m/%d}"                                 # format codes work inside f-strings
'2026/03/01'
```

---

## 4. Date arithmetic

```python
>>> d = date(2026, 3, 1)
>>> d + timedelta(days=7), d - timedelta(days=1)
(datetime.date(2026, 3, 8), datetime.date(2026, 2, 28))
>>> date(2026, 3, 22) - date(2026, 1, 5)               # subtracting gives a timedelta
datetime.timedelta(days=76)
>>> (date(2026, 3, 22) - date(2026, 1, 5)).days
76
>>> t1, t2 = datetime(2026, 3, 1, 9, 10), datetime(2026, 3, 1, 9, 41)
>>> (t2 - t1).total_seconds() / 60                     # minutes between events (sessionization!)
31.0
>>> timedelta(hours=1, minutes=30) > timedelta(minutes=45)
True
```

### Month boundaries (timedelta has no "months")
```python
>>> import calendar
>>> def month_start(d):
...     return d.replace(day=1)
...
>>> def month_end(d):
...     return d.replace(day=calendar.monthrange(d.year, d.month)[1])
...
>>> def add_months(d, n):
...     y, m = divmod(d.month - 1 + n, 12)
...     year, month = d.year + y, m + 1
...     day = min(d.day, calendar.monthrange(year, month)[1])     # clamp: Jan 31 + 1 month → Feb 28
...     return d.replace(year=year, month=month, day=day)
...
>>> month_start(date(2026, 3, 15)), month_end(date(2026, 2, 10))
(datetime.date(2026, 3, 1), datetime.date(2026, 2, 28))
>>> add_months(date(2026, 1, 31), 1), add_months(date(2026, 11, 15), 3)
(datetime.date(2026, 2, 28), datetime.date(2027, 2, 15))
```
(`dateutil.relativedelta(months=1)` from the `python-dateutil` package does this too.)

### ⭐ Date ranges: backfills and partition lists
```python
>>> def date_range(start, end):
...     """Yield every date from start to end, inclusive."""
...     for n in range((end - start).days + 1):
...         yield start + timedelta(days=n)
...
>>> [d.isoformat() for d in date_range(date(2026, 2, 27), date(2026, 3, 2))]
['2026-02-27', '2026-02-28', '2026-03-01', '2026-03-02']
>>> [f"orders/dt={d:%Y-%m-%d}/" for d in date_range(date(2026, 3, 1), date(2026, 3, 3))]
['orders/dt=2026-03-01/', 'orders/dt=2026-03-02/', 'orders/dt=2026-03-03/']
```

---

## 5. ⭐ Time zones

### Naive vs aware
- A **naive** datetime has no time zone: `datetime(2026, 3, 1, 10, 0)`. Is that 10:00 in Mumbai? London? Unknown!
- An **aware** datetime has a `tzinfo` and refers to an exact instant in time.

```python
>>> from zoneinfo import ZoneInfo                      # standard library, 3.9+
>>> utc_ts = datetime(2026, 3, 1, 4, 30, tzinfo=timezone.utc)
>>> ist = utc_ts.astimezone(ZoneInfo("Asia/Kolkata"))  # convert the same instant to another zone
>>> ist
datetime.datetime(2026, 3, 1, 10, 0, tzinfo=zoneinfo.ZoneInfo(key='Asia/Kolkata'))
>>> ist.isoformat()
'2026-03-01T10:00:00+05:30'
>>> utc_ts == ist                                      # the same instant
True
>>> datetime(2026, 3, 1, 10, 0) == utc_ts              # naive vs aware: never equal
False
>>> datetime(2026, 3, 1, 10, 0) < utc_ts
Traceback (most recent call last):
  ...
TypeError: can't compare offset-naive and offset-aware datetimes
```

### Attaching vs converting
```python
>>> naive = datetime(2026, 3, 1, 10, 0)                       # we KNOW the source means IST
>>> aware = naive.replace(tzinfo=ZoneInfo("Asia/Kolkata"))    # attach the zone (no change to the clock time)
>>> aware.astimezone(timezone.utc)                            # convert (the clock time changes)
datetime.datetime(2026, 3, 1, 4, 30, tzinfo=datetime.timezone.utc)
```
`datetime.now(timezone.utc)` gives the current time, aware, in UTC. **Avoid `datetime.utcnow()`**: it returns a naive datetime, and it's deprecated since 3.12.

### Daylight saving time (DST)
India has no DST, but the US and Europe do. Using named zones (`America/New_York`) instead of fixed offsets (`-05:00`) handles it automatically:
```python
>>> ny = ZoneInfo("America/New_York")
>>> datetime(2026, 1, 15, 12, tzinfo=ny).utcoffset(), datetime(2026, 7, 15, 12, tzinfo=ny).utcoffset()
(datetime.timedelta(days=-1, seconds=68400), datetime.timedelta(days=-1, seconds=72000))
```
(That's −5 hours in winter and −4 hours in summer.)

### Rules for pipelines
1. **Store and process timestamps in UTC**; convert to local time only for display or reports.
2. Make datetimes **aware** as early as possible (at ingestion), using the source system's documented zone.
3. Be explicit about the **business day**: a "day" for an Indian business runs 00:00–24:00 IST = 18:30 the previous day → 18:30 UTC.
4. ISO 8601 strings with an offset (`2026-03-01T10:00:00+05:30`) are unambiguous; plain `2026-03-01 10:00` isn't.

---

## 6. Unix epoch timestamps

Many APIs and logs use seconds (or milliseconds) since 1970-01-01 00:00 UTC:
```python
>>> datetime.fromtimestamp(1767225600, tz=timezone.utc)          # always pass tz=, or you get your local time
datetime.datetime(2026, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)
>>> datetime.fromtimestamp(1767225600123 / 1000, tz=timezone.utc)   # milliseconds → divide by 1000
datetime.datetime(2026, 1, 1, 0, 0, 0, 123000, tzinfo=datetime.timezone.utc)
>>> int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp())
1767225600
```
Seconds have 10 digits (for current dates); milliseconds have 13. A "date in 1970" or "year 58000" bug means you mixed them up.

---

## 7. Data engineering patterns

```python
>>> # Watermark-based incremental extraction: fetch rows changed since the last successful run
>>> last_watermark = datetime(2026, 3, 1, 0, 0, tzinfo=timezone.utc)
>>> lookback = timedelta(minutes=10)          # overlap to catch late-committed rows (dedupe them downstream)
>>> since = last_watermark - lookback
>>> f"SELECT * FROM orders WHERE updated_at > '{since.isoformat()}'"   # (use bind parameters in real code: file 14)
"SELECT * FROM orders WHERE updated_at > '2026-02-28T23:50:00+00:00'"
>>> # Business days (skip weekends)
>>> [d.isoformat() for d in date_range(date(2026, 3, 5), date(2026, 3, 10)) if d.weekday() < 5]
['2026-03-05', '2026-03-06', '2026-03-09', '2026-03-10']
>>> # ISO week, for weekly reports
>>> date(2026, 3, 1).isocalendar()[:2]
(2026, 9)
```

---

## In PySpark
| Python | PySpark |
|---|---|
| `strptime(s, "%d/%m/%Y")` | `F.to_date("col", "dd/MM/yyyy")` |
| `strftime("%Y-%m")` | `F.date_format("col", "yyyy-MM")` |
| `d + timedelta(days=7)` | `F.date_add("col", 7)` |
| `(d2 - d1).days` | `F.datediff("d2", "d1")` |
| `astimezone(ZoneInfo("Asia/Kolkata"))` | `F.from_utc_timestamp("ts", "Asia/Kolkata")` |
| `fromtimestamp(x, tz=utc)` | `F.from_unixtime("x")` / `F.timestamp_seconds("x")` |
| Session time zone | `spark.conf.set("spark.sql.session.timeZone", "UTC")`: set it explicitly in jobs! |

## Common mistakes
1. `%M` (minute) vs `%m` (month)
2. Naive datetimes in pipelines; mixing naive and aware values
3. `datetime.utcnow()` (naive, deprecated)
4. Fixed offsets instead of named zones for DST regions
5. Guessing ambiguous formats (03/04)
6. Seconds vs milliseconds in epoch values
7. `fromtimestamp()` without `tz=` (it depends on the server's local zone!)
8. Treating "today" as the business date in a pipeline (pass the run date explicitly)

## Interview questions
1. `strptime` vs `strftime`?
2. Naive vs aware datetimes?
3. Why store timestamps in UTC?
4. How do you add a month to a date correctly?
5. How do you compute the minutes between two timestamps?
6. How do you generate all the dates between two dates?
7. How would you handle a source that sends dates in two different formats?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#12-datetime-and-timezones))
1. Parse every `order_date` in `orders.csv` using `parse_date` (accepting `%Y-%m-%d` and `%d/%m/%Y`), and print the orders per month.
2. From `events.jsonl`, compute the minutes between consecutive events for each user (skip the bad line).
3. Write `business_days_between(start, end)` that counts the weekdays, inclusive.
4. Convert `"2026-03-01T22:30:00Z"` to India time, and give its date in IST.
5. Given a run date, return the list of the previous 7 daily partition paths `orders/dt=YYYY-MM-DD/` (most recent first).

**Next:** [13-apis-with-requests.md](13-apis-with-requests.md)
