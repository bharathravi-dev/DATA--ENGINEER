"""Fast checks of the Chapter 25 tools (no Spark; about 10 seconds)."""
import copy
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import duckdb
import pandas as pd
import pytest

import adr
import contract as ct
import decide
import mesh_policy as mp
import semantic
from common import order_events, restaurants, true_net_revenue


@pytest.fixture(scope="module")
def events():
    return order_events(4_000, seed=5, days=1)


def test_semantic_layer_matches_agreed_definition(events):
    con = duckdb.connect()
    con.register("ev", pd.DataFrame(events))
    con.execute("CREATE TABLE order_events AS SELECT * FROM ev")
    con.register("rs", pd.DataFrame(restaurants(), columns=["restaurant_id", "name", "city", "cuisine"]))
    con.execute("CREATE TABLE restaurants AS SELECT * FROM rs")
    rows = con.execute(semantic.compile_query(["net_revenue"], ["city"], where="day = DATE '2026-03-01'")).fetchall()
    assert dict(rows) == true_net_revenue(events, date(2026, 3, 1))


def test_semantic_layer_rejects_unknown_metric():
    with pytest.raises(KeyError):
        semantic.compile_query(["revenue"], ["city"])


def test_contract_rename_is_breaking_and_needs_major():
    v1 = ct.load(ROOT / "contracts/orders_v1.yaml")
    ok, msgs = ct.gate(v1, ct.load(ROOT / "contracts/orders_v1_1_proposed.yaml"))
    assert not ok and any("amount" in m and "BREAKING" in m for m in msgs)
    assert ct.gate(v1, ct.load(ROOT / "contracts/orders_v2.yaml"))[0]


def test_contract_adding_optional_column_is_compatible():
    v1 = ct.load(ROOT / "contracts/orders_v1.yaml")
    v11 = copy.deepcopy(v1)
    v11["version"] = "1.1.0"
    v11["schema"].append({"name": "coupon_code", "type": "string", "required": False})
    ok, msgs = ct.gate(v1, v11)
    assert ok and msgs[-1] == "PASS"


def test_contract_validate_catches_unit_change(events):
    v1 = ct.load(ROOT / "contracts/orders_v1.yaml")
    df = pd.DataFrame(events)[[f["name"] for f in v1["schema"]]]
    assert ct.validate(df, v1) == []
    df["amount"] = df["amount"] * 100
    assert any("above 50000" in p for p in ct.validate(df, v1))


def test_mesh_policy_blocks_bad_product_and_finds_cycle():
    products = mp.load(ROOT / "products")
    assert any(s == "ERROR" for s, _ in mp.check_product(products["payments.settlements"]))
    assert mp.check_product(products["orders.delivered_orders"]) == []
    assert any("cycle" in m for _, _, m in mp.check_graph(products))


def test_decision_robustness():
    d = decide.load(ROOT / "decisions/realtime_store.yaml")
    win, flips = decide.sensitivity(d)
    assert win == "Apache Pinot" and flips
    assert decide.scores(d)["Lakehouse SQL warehouse"] is None       # fails a minimum
    win, flips = decide.sensitivity(decide.load(ROOT / "decisions/table_format.yaml"))
    assert win == "Delta Lake" and not flips


def test_adr_lint_and_template(tmp_path):
    assert adr.lint(ROOT / "adrs", out=lambda *_: None) == 0
    p = adr.new(tmp_path, "Pick a thing", today="2026-12-15")
    assert p.name == "0001-pick-a-thing.md"
    assert adr.lint_one(p, {"0001"})                                   # template placeholders fail


def test_kappa_replay_equals_truth(events):
    from common import TEST_RESTAURANTS
    state = {}
    for e in events:
        if e["restaurant_id"] in TEST_RESTAURANTS:
            continue
        k = e["city"]
        state[k] = state.get(k, 0.0) + {"delivered": e["amount"], "refunded": -e["amount"]}.get(e["type"], 0.0)
    day_events = [e for e in events if e["event_time"].date() == date(2026, 3, 1)]
    assert len(day_events) < len(events)           # some refunds land on day 2
    truth_all = {}
    for d in {e["event_time"].date() for e in events}:
        for c, v in true_net_revenue(events, d).items():
            truth_all[c] = truth_all.get(c, 0) + v
    assert all(abs(state[c] - truth_all[c]) < 0.05 for c in truth_all)
