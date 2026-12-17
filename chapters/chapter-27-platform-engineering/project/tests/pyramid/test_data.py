"""Data tests: checks on the output of a run over realistic data. In production these run after every load."""
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pipeline_under_test as p
from common import order_events, restaurants


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    src = pd.DataFrame(order_events(5_000, seed=44, days=1))[["event_id", "order_id", "type", "city", "restaurant_id", "amount"]]
    if os.environ.get("PIPELINE_BUG") == "upstream_dupes":
        src = pd.concat([src, src.sample(150, random_state=1)])      # producer retries
    src.to_csv(d / "o.csv", index=False)
    pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]).to_csv(d / "r.csv", index=False)
    silver, gold = p.run(d / "o.csv", d / "r.csv")
    return src, silver, gold


def test_event_id_unique(run):
    _, silver, _ = run
    assert not silver["event_id"].duplicated().any(), f"{int(silver['event_id'].duplicated().sum())} duplicate events"


def test_no_null_city(run):
    assert run[1]["city"].notna().all()


def test_gold_reconciles_with_source(run):
    src, _, gold = run
    distinct = src.drop_duplicates("event_id")
    expected = (distinct.loc[distinct.type == "delivered", "amount"].sum()
                - distinct.loc[distinct.type == "refunded", "amount"].sum())
    assert abs(gold["net_revenue"].sum() - expected) < 0.05
