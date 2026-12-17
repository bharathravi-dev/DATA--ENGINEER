"""Lesson 11: assets (Airflow 2: datasets). The consumer has no time schedule: it runs whenever the producer updates the asset."""
import pendulum
from airflow.sdk import DAG, Asset, task

import foodrun_lib as lib

REVENUE = Asset("foodrun://warehouse/daily_city_revenue")
RATINGS = Asset("foodrun://warehouse/ratings")

with DAG(dag_id="l11_producer_revenue", schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson11"]) as p1:
    @task(outlets=[REVENUE])
    def build_revenue(**ctx):
        lib.note("l11_assets", f"producer: updated {REVENUE.uri} for {ctx['ds']}")
    build_revenue()

with DAG(dag_id="l11_producer_ratings", schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson11"]) as p2:
    @task(outlets=[RATINGS])
    def build_ratings():
        lib.note("l11_assets", f"producer: updated {RATINGS.uri}")
    build_ratings()

with DAG(dag_id="l11_consumer_dashboard", schedule=(REVENUE & RATINGS), start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
         tags=["ch16", "lesson11"]) as c:
    @task
    def refresh_dashboard(**ctx):
        events = ctx["triggering_asset_events"]
        lib.note("l11_assets", f"consumer: dashboard refreshed, triggered by {sorted(str(a.uri) for a in events)}")
    refresh_dashboard()
