"""DAG integrity tests (the CI check every Airflow repo should have) + unit tests for the FoodRun helpers."""
import pytest


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}
    assert len(dagbag.dags) >= 19


def test_every_dag_is_tagged_for_the_chapter(dagbag):
    assert all("ch16" in d.tags for d in dagbag.dags.values())


def test_no_dag_catches_up_by_accident(dagbag):
    catchup = {d.dag_id for d in dagbag.dags.values() if d.catchup}
    assert catchup == {"l03_catchup_trigger", "l03_catchup_interval"}            # the two demos, which have end_date
    assert all(dagbag.dags[d].end_date is not None for d in catchup)


def test_mini_project_structure(dagbag):
    d = dagbag.dags["foodrun_daily_orders"]
    assert type(d.timetable).__name__ == "CronDataIntervalTimetable"
    assert d.get_task("list_city_files").upstream_task_ids == {"wait_for_landing"}
    assert d.get_task("load_city").upstream_task_ids == {"list_city_files"}
    assert d.get_task("check_row_counts").retries == 0                            # quality gate fails fast
    assert d.get_task("load_city").retries == 2
    assert [o.uri for o in d.get_task("build_daily_revenue").outlets] == ["foodrun://warehouse/daily_city_revenue"]
    assert d.get_task("wait_for_landing").deferrable


def test_make_landing_is_deterministic(foodrun_home):
    lib = foodrun_home
    p1 = lib.make_landing("2026-03-01", n_per_city=20)
    a = [lib.read_csv(p) for p in p1]
    p2 = lib.make_landing("2026-03-01", n_per_city=20)
    assert a == [lib.read_csv(p) for p in p2]
    assert (lib.LANDING / "2026-03-01" / "_SUCCESS").exists()


def test_validate_rejects_small_amounts():
    import foodrun_lib as lib
    good, bad = lib.validate([{"order_id": "a", "amount": 10.0}, {"order_id": "b", "amount": 60.0}], 50)
    assert [r["order_id"] for r in good] == ["b"] and bad == 1


def test_partition_load_is_idempotent_and_append_is_not(foodrun_home):
    lib = foodrun_home
    rows = [r for p in lib.make_landing("2026-03-02", n_per_city=10) for r in lib.read_csv(p)]
    for _ in range(3):
        lib.load_partition("2026-03-02", rows)
    assert lib.query("SELECT count(*) FROM orders")[0][0] == 30
    lib.load_append(rows)
    assert lib.query("SELECT count(*) FROM orders")[0][0] == 60


def test_city_partition_only_replaces_that_city(foodrun_home):
    lib = foodrun_home
    rows = [r for p in lib.make_landing("2026-03-03", n_per_city=10) for r in lib.read_csv(p)]
    lib.load_partition("2026-03-03", rows)
    lib.load_partition("2026-03-03", [r for r in rows if r["city"] == "Pune"][:3], city="Pune")
    counts = dict(lib.query("SELECT city, count(*) FROM orders GROUP BY city"))
    assert counts == {"Pune": 3, "Chennai": 10, "Mumbai": 10}
