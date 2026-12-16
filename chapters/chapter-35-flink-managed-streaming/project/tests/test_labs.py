"""Tests for Chapter 35. Each lab returns its checks; a test asserts they hold."""
import pytest

from common import make_events


def test_generator_is_deterministic_and_messy():
    a, b = make_events(), make_events()
    assert a == b
    ids = [e["event_id"] for e in a]
    assert len(ids) > len(set(ids))                      # duplicate sends exist
    assert any(e["delay_s"] > 180 for e in a)            # very late events exist


def test_lab02_keyed_reduce():
    import lab_02_datastream_basics as lab
    r = lab.main(quiet=True)
    assert r["ok"] and r["one_subtask_per_key"]


def test_lab03_watermarks_and_late_data():
    import lab_03_event_time_windows as lab
    r = lab.main(quiet=True)
    assert r["sql5_ok"] and r["sql10_ok"] and r["late_ok"]
    assert r["dropped5"] > 0 and r["dropped10"] == 0


def test_lab04_state_and_timers():
    import lab_04_state_and_timers as lab
    r = lab.main(quiet=True)
    assert r["dups_ok"] and r["alerts_ok"]


@pytest.mark.slow
def test_lab05_exactly_once_after_crash_and_savepoint(stack):
    import lab_05_checkpoints_exactly_once as lab
    r = lab.main(quiet=True)
    assert r["restarts"] >= 1
    assert r["exactly_once"] and r["windows_ok"] and r["dup_windows"] == 0


def test_lab06_changelog_and_joins(stack):
    import lab_06_sql_joins_changelog as lab
    r = lab.main(quiet=True)
    assert all(r.values()), r


def test_lab07_cdc_to_paimon(stack):
    import lab_07_cdc_to_paimon as lab
    r = lab.main(quiet=True)
    assert all(r.values()), r


def test_mini_project(stack):
    from mini_project import foodrun_live_ops as mp
    r = mp.main(quiet=True)
    assert r["windows_ok"] and r["status_ok"] and r["alerts_ok"]
    assert r["differ"] == 8
