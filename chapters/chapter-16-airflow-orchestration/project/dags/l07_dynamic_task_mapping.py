"""Lesson 07: dynamic task mapping. The number of files isn't known until runtime: one mapped task instance per file."""
import pendulum
from airflow.sdk import dag, task

import foodrun_lib as lib

DAG_ID = "l07_dynamic_task_mapping"


@dag(dag_id=DAG_ID, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson07"],
     params={"cities": ["Pune", "Chennai", "Mumbai", "Delhi", "Kochi"]})
def mapping_demo():

    @task
    def discover(**ctx) -> list[str]:
        paths = lib.make_landing(ctx["ds"], cities=ctx["params"]["cities"], n_per_city=80)
        lib.note(DAG_ID, f"discover: found {len(paths)} files at runtime")
        return paths

    @task(map_index_template="{{ city }}")
    def process(path: str, min_amount: float) -> dict:
        from airflow.sdk import get_current_context
        rows = lib.read_csv(path)
        good, bad = lib.validate(rows, min_amount)
        city = rows[0]["city"]
        get_current_context()["city"] = city                     # names the mapped instance in the UI
        return {"city": city, "orders": len(good), "revenue": round(sum(r["amount"] for r in good), 2)}

    @task
    def summarize(results: list[dict]):
        results = list(results)
        lib.note(DAG_ID, f"summarize: {len(results)} mapped results, total revenue {round(sum(r['revenue'] for r in results), 2)}")
        for r in sorted(results, key=lambda r: r["city"]):
            lib.note(DAG_ID, f"   {r['city']:8s} {r['orders']} orders {r['revenue']}")

    @task
    def tag(city: str, tier: int):
        return f"{city}:{tier}"

    results = process.partial(min_amount=50).expand(path=discover())       # partial = constant, expand = mapped
    summarize(results)
    tag.expand_kwargs([{"city": "Pune", "tier": 1}, {"city": "Kochi", "tier": 2}])   # map over argument sets


mapping_demo()
