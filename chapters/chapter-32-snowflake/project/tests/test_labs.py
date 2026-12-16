"""Each lab's key claim, checked."""
from labs import (lab_03_semi_structured, lab_04_merge_qualify_scd2, lab_05_streams_tasks_sim, lab_06_pruning,
                  lab_07_cost, lab_08_rbac_policies, lab_09_snowpark)
from labs.lab_02_loading import load
from common import make_data, q, snowflake
from mini_project import foodrun_on_snowflake


def test_copy_loads_once():
    make_data()
    with snowflake() as cur:
        res = load(cur)
        assert res["events_copy"][0][1] == "LOADED"
        q(cur, "COPY INTO raw.order_events FROM @raw.landing/order_events.json FILE_FORMAT = (TYPE = JSON)")
        assert q(cur, "SELECT count(*) FROM raw.order_events")[0][0] == res["events_copy"][0][3]


def test_flatten_matches_python():
    r = lab_03_semi_structured.main()
    assert abs(r["snowflake"] - r["python"]) < 0.01


def test_merge_is_idempotent_and_scd2_correct():
    r = lab_04_merge_qualify_scd2.main()
    assert int(r["merge2"][0]) == 0 and int(r["merge2"][1]) == 0
    assert tuple(int(x) for x in r["scd2"]) == (304, 301)


def test_stream_rules():
    r = lab_05_streams_tasks_sim.main()
    assert r["first"] == [(1, "delivered", "INSERT", False), (2, "placed", "INSERT", False)]
    assert [x[1] for x in r["runs"]][1:3] == ["SKIPPED (no warehouse started)"] * 2


def test_clustering_prunes():
    r = lab_06_pruning.main()
    assert r["clustered on order_date"][0] < r["arrival order (by time)"][0] < r["random load order"][0]
    assert r["city_scan"] == 200


def test_cost_shapes():
    rows = lab_07_cost.main()
    xs600, xs60 = rows[0], rows[1]
    assert xs60["credits"] < xs600["credits"]                      # shorter auto-suspend is cheaper here
    nightly = [r for r in rows if r["resumes"] == 1 and r["query_s"] > 100]
    assert max(r["credits"] for r in nightly) / min(r["credits"] for r in nightly) < 1.2   # same work, ~same credits


def test_rbac_and_policies():
    r = lab_08_rbac_policies.main()
    assert r[("etl_svc", "SELECT", "MARTS.ORDERS")] is False
    assert r[("ravi", "INSERT", "RAW.ORDER_EVENTS")] is True        # inherited from LOADER
    rows = lab_08_rbac_policies.select_orders("meera")
    assert {x["city"] for x in rows} == {"Chennai", "Bengaluru"} and all("*" in x["phone"] for x in rows)


def test_snowpark_matches_sql():
    sp = dict((c, rev) for c, _, rev in lab_09_snowpark.main())
    with snowflake() as cur:
        load(cur)
        q(cur, """CREATE OR REPLACE TABLE core.orders (order_id INT, customer_id INT, restaurant_id INT, city STRING,
                  status STRING, event_ts TIMESTAMP_NTZ, amount NUMBER(12,2))""")
        q(cur, lab_04_merge_qualify_scd2.MERGE_ORDERS)
        sql = dict((c, float(v)) for c, v in q(cur, "SELECT city, sum(amount) FROM core.orders WHERE status='delivered' GROUP BY 1"))
    assert all(abs(sp[c] - sql[c]) < 0.05 for c in sql)


def test_mini_project():
    r = foodrun_on_snowflake.main()
    assert r["batch1"] == r["truth1"] and r["batch2"] == r["truth2"] and r["rerun_same"]
