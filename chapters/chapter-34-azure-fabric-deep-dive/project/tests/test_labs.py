"""Checks on the labs and mini project. Stack tests skip when infra/up.sh isn't running."""
import pytest


def test_storage_landing_and_sas(stack):
    from labs import lab_02_storage_sas
    r = lab_02_storage_sas.main()
    assert r["blobs"] == 7 and r["rows"] == 1051
    assert r["write"].startswith("refused") and r["expired"].startswith("refused")


def test_eventhubs_partitions_groups_checkpoints(stack):
    from labs import lab_03_eventhubs
    r = lab_03_eventhubs.main()
    assert r["lake"] == r["rt"] == r["sent"] and r["one_partition_per_city"]
    assert r["first"] + r["resumed"] == r["sent"] and r["overlap"] == 0


@pytest.mark.slow
def test_lakehouse_spark_delta():
    from labs import lab_04_lakehouse_spark
    r = lab_04_lakehouse_spark.main()
    assert r["gold_ok"] and r["merge1"] == 6 and r["merge2"] == 0
    assert r["after"] < r["before"] and r["v5"] == 600 and "tip" in r["cols"]


def test_incremental_copy_watermark_vs_change_tracking(stack):
    from labs import lab_05_incremental_copy
    r = lab_05_incremental_copy.main()
    assert r["rerun"] == 0 and not r["watermark_equal"] and r["ct_equal"]


def test_tsql_star_merge_rls_masking(stack):
    from labs import lab_06_tsql_warehouse
    r = lab_06_tsql_warehouse.main()
    assert r["running_ok"] and r["merge"] == [4, 0]
    assert r["rls"]["meera"] == ["Bengaluru", "Chennai"] and len(r["rls"]["arjun"]) == 4
    assert r["masked"].startswith("XXXXXX") and r["unmasked"].startswith("98")


def test_kql_update_policy_funnel_mv_anomaly(stack):
    from labs import lab_07_kql_eventhouse
    r = lab_07_kql_eventhouse.main()
    assert r["typed"] == r["expected_typed"] == r["raw"] - 2
    assert r["by_name_ok"] and r["funnel_ok"] and r["latest"] == r["mv"]
    assert {"10:40", "10:50"} <= set(r["anomalies"])


def test_mini_project(stack):
    from mini_project import foodrun_on_fabric
    assert all(foodrun_on_fabric.main().values())
