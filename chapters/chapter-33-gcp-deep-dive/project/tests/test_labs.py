"""Fast checks on the labs. Emulator tests skip when ./emulators.sh isn't up."""
from labs import lab_03_bigquery_sql, lab_04_bq_cost, lab_06_beam_batch, lab_07_beam_streaming_windows


def test_bigquery_sql_answers_match_python():
    assert all(lab_03_bigquery_sql.main()["oks"])


def test_limit_does_not_reduce_bytes_and_filters_do():
    b = lab_04_bq_cost.main()["bytes"]
    assert b[0] == b[1]                 # LIMIT changes nothing
    assert b[0] > b[2] > b[3] > b[4]    # columns, partitions, clustering each cut bytes


def test_breakeven_is_about_700_tib():
    assert round(lab_04_bq_cost.main()["breakeven_tib"]) == 701


def test_beam_batch_matches_pandas_and_dead_letters():
    r = lab_06_beam_batch.main()
    assert r["ok"] and r["dead"] == 3 and r["rows"] == 28


def test_late_data_panes():
    panes = lab_07_beam_streaming_windows.main(5, quiet=True)
    pune = [(n, t) for start, city, n, t, _ in panes if start == 0 and city == "Pune"]
    assert pune == [(3, "ON_TIME"), (4, "LATE")]


def test_gcs_landing_is_rerun_safe(emulators):
    from labs import lab_02_gcs
    r = lab_02_gcs.main()
    assert r["rows"] == 1028 and r["objects"] == 7 and r["tiered"] < r["flat"]


def test_pubsub_filter_ordering_and_dlq(emulators):
    from labs import lab_05_pubsub
    r = lab_05_pubsub.main()
    assert r["received"] == r["published"]
    assert r["ios"][0] == r["ios"][1] and r["ordered"]
    assert r["attempts"] == [1, 2, 3, 4, 5] and r["dlq"] == [r["bad_id"]]


def test_bigtable_prefix_scan_and_hotspot(emulators):
    from labs import lab_08_bigtable
    r = lab_08_bigtable.main()
    assert r["latest_ok"]
    assert max(r["spread"]["timestamp first   ts#customer"]) == 1.0
    assert max(r["spread"]["customer first    customer#rev_ts"]) < 0.35


def test_mini_project_end_to_end(emulators):
    from mini_project import foodrun_on_gcp
    assert all(foodrun_on_gcp.main().values())
