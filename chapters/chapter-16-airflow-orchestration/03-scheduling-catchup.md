# 03: Scheduling, `start_date`, `catchup`, Cron and Timetables ⭐⭐

> "Why did my DAG run for yesterday?", "why didn't it run at all?", "why are there 300 runs?" are the classic Airflow confusions. They all come from logical dates, data intervals and catchup, and Airflow 3 changed the default meaning. This lab makes the difference visible.

## What you'll learn
- Schedule forms: cron, presets, `timedelta`, timetables, assets, `None`
- Logical date vs data interval vs run time, in Airflow 3 and Airflow 2 style
- `start_date`, `end_date`, `catchup`, `max_active_runs`
- Timezones

**DAG:** [project/dags/l03_scheduling.py](project/dags/l03_scheduling.py) · **Lab:** [project/labs/lab_03_scheduling_catchup.py](project/labs/lab_03_scheduling_catchup.py) · output [results/labs/lab_03_scheduling_catchup.txt](project/results/labs/lab_03_scheduling_catchup.txt)

---

## 1. Schedule forms
| `schedule=` | Meaning |
|---|---|
| `None` | Only manual/API/asset-triggered |
| `"@daily"`, `"@hourly"`, `"@weekly"`, `"@once"` | Presets |
| `"30 6 * * 1-5"` | Cron: minute hour day-of-month month day-of-week (06:30 Mon–Fri) |
| `timedelta(hours=6)` | Every 6 hours from start_date |
| `CronDataIntervalTimetable(...)`, `CronTriggerTimetable(...)`, custom | Timetables: full control |
| `[asset]`, `asset1 & asset2`, `AssetOrTimeSchedule(...)` | Data-aware (lesson 11) |

Cron cheat sheet: `0 * * * *` hourly · `0 2 * * *` daily 02:00 · `*/15 * * * *` every 15 min · `0 6 1 * *` monthly on the 1st · `0 0 * * 0` Sundays.

## 2. Lab: same days, two timetables, catchup=True, start 03-01, end 03-04
```
l03_catchup_trigger  (schedule="@daily" -> CronTriggerTimetable, the Airflow 3 default)
    scheduled__2026-03-01T00:00:00  logical_date=2026-03-01T00:00
    task saw: ds=2026-03-01 interval=[03-01 00:00, 03-01 00:00)          <- a point in time
l03_catchup_interval (CronDataIntervalTimetable("0 0 * * *"), Airflow 2 style)
    scheduled__2026-03-02T00:00:00  logical_date=2026-03-01T00:00
    task saw: ds=2026-03-01 interval=[03-01 00:00, 03-02 00:00)          <- the whole day, run starts when it ends
```
Both created **4 runs** when unpaused, because `catchup=True` fills every missed slot between `start_date` and now (capped by `end_date`).

| | CronTriggerTimetable (Airflow 3 default for cron) | CronDataIntervalTimetable (Airflow 2 default) |
|---|---|---|
| Run at 03-02 00:00 has logical date | 03-02 00:00 | 03-01 00:00 |
| Data interval | [03-02, 03-02) (empty) | [03-01, 03-02) |
| "Process yesterday's data" | use `logical_date - 1 day` (`{{ macros.ds_add(ds, -1) }}`) | use `ds` / `data_interval_start` |

**Rule for pipelines:** decide which day of data a run processes from the logical date or data interval, never from `now()`. Then backfills and reruns process the right day (lesson 09). The mini project uses CronDataIntervalTimetable so `ds` is the day of data.

## 3. start_date, catchup, end_date
- `start_date`: first possible logical date. Must be **static** (a fixed date). A dynamic `datetime.now()` start date means "never quite due".
- `catchup=True`: create runs for every missed slot since `start_date` (or since the last run) when unpaused. Default **False** in Airflow 3. Unpausing an old DAG with catchup=True can create hundreds of runs: use explicit backfills instead.
- `catchup=False`: only the latest slot runs on unpause.
- `end_date`: no runs after it. `max_active_runs`: how many runs of this DAG at once (catchup and backfills respect it).

## 4. Timezones
```
next 3 runs of '30 6 * * 1-5' in Asia/Kolkata:
    2026-12-15T01:00:00+00:00   2026-12-16T01:00:00+00:00   2026-12-17T01:00:00+00:00
```
Give `start_date` a timezone (`pendulum.datetime(2026, 3, 1, tz="Asia/Kolkata")`) and cron is evaluated in that zone, including DST changes for zones that have them. Airflow stores and shows UTC by default. Prefer UTC for data pipelines; use local zones for business-facing deadlines.

## 5. Interview answer
> "The logical date identifies which data a run is for; in Airflow 2 a daily run for Monday starts after Monday ends, with a data interval of that day. Airflow 3's default cron timetable sets the logical date to the run time instead, so I pick the timetable deliberately and derive the partition from the logical date, never from now(). start_date is static, catchup decides whether missed intervals are created on unpause, and I use explicit backfills for history."

---

**Next:** [04: XComs, Variables and Connections](04-xcom-variables-connections.md)
