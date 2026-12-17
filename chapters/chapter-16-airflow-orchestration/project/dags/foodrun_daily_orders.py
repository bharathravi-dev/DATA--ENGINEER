"""Chapter 16 mini project: the FoodRun daily orders pipeline.

  wait_for_landing (deferrable sensor on landing/<ds>/_SUCCESS)
    -> list_city_files -> load_city.expand(path)   (one mapped task per city file: validate + idempotent partition load)
    -> check_row_counts (data quality gate: fails the run if a city loaded nothing or too many rows were rejected)
    -> build_daily_revenue (outlet: Asset foodrun://warehouse/daily_city_revenue)
foodrun_daily_report (asset-scheduled) writes a report each time revenue is rebuilt.

Schedule: CronDataIntervalTimetable("0 0 * * *"): the run for day D starts after D ends, with ds = D (the data
interval start). Idempotent: safe to rerun or backfill any day.
"""
from datetime import timedelta

import pendulum
from airflow.providers.standard.sensors.filesystem import FileSensor
from airflow.sdk import DAG, Asset, CronDataIntervalTimetable, Variable, task

import foodrun_lib as lib

REVENUE = Asset("foodrun://warehouse/daily_city_revenue")
DAG_ID = "foodrun_daily_orders"


def alert(context):
    ti = context["ti"]
    lib.note(DAG_ID, f"ALERT {ti.task_id} failed for {context['ds']} (try {ti.try_number}): {str(context.get('exception'))[:60]}")


with DAG(
    dag_id=DAG_ID,
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
    catchup=False,                   # history is loaded with an explicit backfill, not by accident
    max_active_runs=3,
    tags=["ch16", "foodrun", "mini-project"],
    default_args={"owner": "data-eng", "retries": 2, "retry_delay": timedelta(seconds=5),
                  "retry_exponential_backoff": True, "on_failure_callback": alert},
    doc_md=__doc__,
) as dag:

    wait = FileSensor(task_id="wait_for_landing", filepath=str(lib.LANDING / "{{ ds }}" / "_SUCCESS"),
                      fs_conn_id="fs_default", deferrable=True, poke_interval=5, timeout=timedelta(hours=6).total_seconds())

    @task
    def list_city_files(**ctx) -> list[str]:
        files = sorted(str(p) for p in (lib.LANDING / ctx["ds"]).glob("orders_*.csv"))
        if not files:
            raise FileNotFoundError(f"no city files for {ctx['ds']}")
        return files

    @task(map_index_template="{{ city }}")
    def load_city(path: str, **ctx) -> dict:
        from airflow.sdk import get_current_context
        rows = lib.read_csv(path)
        good, rejected = lib.validate(rows, float(Variable.get("min_order_amount", default=50)))
        city = rows[0]["city"] if rows else "unknown"
        get_current_context()["city"] = city
        lib.load_partition(ctx["ds"], good, city=city)                    # delete-insert for (day, city)
        return {"city": city, "loaded": len(good), "rejected": rejected}

    @task(retries=0)                     # retrying won't fix bad data: fail fast and alert
    def check_row_counts(results: list[dict], **ctx):
        results = list(results)
        for r in results:
            total = r["loaded"] + r["rejected"]
            if r["loaded"] == 0 or r["rejected"] / max(total, 1) > 0.2:
                raise ValueError(f"quality gate: {r}")
        in_table = lib.query("SELECT count(*) FROM orders WHERE order_date = ?", [ctx["ds"]])[0][0]
        expected = sum(r["loaded"] for r in results)
        if in_table != expected:
            raise ValueError(f"table has {in_table} rows for {ctx['ds']}, expected {expected}")
        lib.note(DAG_ID, f"{ctx['ds']} quality ok: {expected} rows, {sum(r['rejected'] for r in results)} rejected")

    @task(outlets=[REVENUE])
    def build_daily_revenue(**ctx):
        out = lib.build_daily_revenue(ctx["ds"])
        lib.note(DAG_ID, f"{ctx['ds']} revenue: " + ", ".join(f"{c} {n}/{rev:,.2f}" for c, n, rev in out))

    files = list_city_files()
    wait >> files                        # list files only after the sensor saw _SUCCESS
    results = load_city.expand(path=files)
    check_row_counts(results) >> build_daily_revenue()


with DAG(dag_id="foodrun_daily_report", schedule=[REVENUE], start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
         tags=["ch16", "foodrun", "mini-project"], max_active_runs=1) as report_dag:

    @task
    def write_report(**ctx):
        days = lib.query("SELECT count(DISTINCT order_date), round(sum(revenue), 2) FROM daily_city_revenue")[0]
        lib.note("foodrun_daily_report", f"report refreshed: {days[0]} days in daily_city_revenue, total revenue {days[1]:,.2f}")

    write_report()
