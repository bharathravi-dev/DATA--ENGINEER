# 11: Assets (Datasets): Data-aware Scheduling

> Instead of "run the dashboard at 06:00 and hope revenue is done", say "run the dashboard when revenue has been updated". Assets (called Datasets in Airflow 2.4–2.x) let producer tasks announce updates and consumer DAGs run on them.

## What you'll learn
- `Asset`, `outlets`, and asset schedules (`[a]`, `a & b`, `a | b`)
- Triggering events and `triggering_asset_events`
- AssetOrTimeSchedule, asset watchers, and cross-team contracts

**DAG:** [project/dags/l11_assets.py](project/dags/l11_assets.py) · **Lab:** [project/labs/lab_11_assets.py](project/labs/lab_11_assets.py) · output [results/labs/lab_11_assets.txt](project/results/labs/lab_11_assets.txt)

---

## 1. Code
```python
REVENUE = Asset("foodrun://warehouse/daily_city_revenue")
RATINGS = Asset("foodrun://warehouse/ratings")

@task(outlets=[REVENUE])                 # success of this task = an asset event
def build_revenue(): ...

with DAG(dag_id="l11_consumer_dashboard", schedule=(REVENUE & RATINGS), ...):     # both must update
    @task
    def refresh_dashboard(**ctx):
        events = ctx["triggering_asset_events"]
```

## 2. Lab
```
after the revenue producer: consumer runs = 0 (waiting for ratings too)
after the ratings producer: consumer runs = 1, run_type=asset_triggered, state=success
consumer: dashboard refreshed, triggered by ['foodrun://warehouse/daily_city_revenue', 'foodrun://warehouse/ratings']
```
The mini project uses the same idea: `foodrun_daily_report` runs every time `build_daily_revenue` updates the revenue asset (8 times during the backfill and reruns).

## 3. More options
- `schedule=[a, b]` is AND in Airflow 3 (like `a & b`); `a | b` = either one. ⚠️ VERIFY: in Airflow 2.x a list meant "all of them" too.
- `AssetOrTimeSchedule(timetable=..., assets=...)`: run on a schedule **or** when data arrives.
- Asset events can carry `extra` metadata (row counts, partition) via `outlet_events` / `Metadata`.
- **Asset watchers** (Airflow 3): an asset can be updated by an external event (e.g. a message queue trigger), so DAGs react to events outside Airflow ⚠️ VERIFY supported triggers.
- Assets only know what Airflow tasks report: if a non-Airflow system writes the table, emit the event via the REST API (`POST /api/v2/assets/events`).
- Assets are a contract between teams: the URI names a table; consumers don't need to know which DAG produces it.

## 4. Interview answer
> "Assets make scheduling data-aware: a producer task declares an asset as an outlet and its success emits an event; consumer DAGs scheduled on that asset, or a combination with AND/OR logic, run when the data is updated instead of at a guessed time. It decouples teams and removes sensor polling between DAGs."

---

**Next:** [12: Triggering Databricks, EMR, Glue and dbt from Airflow](12-triggering-external-jobs.md)
