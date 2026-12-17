import json
import socket

import pytest

from pipeline.order_events import NEXT, apply_event, city_revenue, generate_events, init_db, key_of


def kafka_up():
    try:
        socket.create_connection(("localhost", 9092), timeout=1).close()
        return True
    except OSError:
        return False


def test_generated_orders_follow_the_state_machine():
    events, truth = generate_events(n_orders=300, bad_every=0)
    last = {}
    for raw in events:
        ev = json.loads(raw)
        prev = last.get(ev["order_id"])
        assert ev["status"] in NEXT[prev]
        last[ev["order_id"]] = ev["status"]
    assert len(last) == 300 and set(truth) <= {"Bengaluru", "Chennai", "Hyderabad", "Mumbai", "Pune"}


def test_apply_event_ignores_redelivered_events(tmp_path):
    con = init_db(tmp_path / "s.db")
    ev = {"order_id": 1, "seq": 1, "status": "CREATED", "city": "Pune", "amount": 100.0}
    assert apply_event(con, ev) == "applied"
    assert apply_event(con, ev) == "duplicate"
    assert apply_event(con, {**ev, "seq": 2, "status": "ACCEPTED"}) == "applied"
    assert apply_event(con, {**ev, "seq": 3, "status": "DELIVERED"}) == "applied"
    assert apply_event(con, {**ev, "seq": 2, "status": "ACCEPTED"}) == "duplicate"     # old event can't roll back state
    assert city_revenue(con) == {"Pune": 100.0}


def test_apply_event_rejects_impossible_transitions(tmp_path):
    con = init_db(tmp_path / "s.db")
    with pytest.raises(ValueError, match="invalid transition None -> DELIVERED"):
        apply_event(con, {"order_id": 9, "seq": 1, "status": "DELIVERED", "city": "Pune", "amount": 1.0})
    with pytest.raises(ValueError, match="missing field"):
        apply_event(con, {"order_id": 9, "seq": 1})


def test_key_is_order_id_so_each_orders_events_share_a_partition():
    assert key_of('{"order_id": 42, "seq": 1}') == "42"
    assert key_of("{broken") == "unparseable"


@pytest.mark.skipif(not kafka_up(), reason="needs the local Kafka cluster (./kafka/start_cluster.sh)")
def test_end_to_end_with_a_crashing_worker_matches_ground_truth(tmp_path):
    from pipeline.order_events import run_demo
    got, truth = run_demo(n_orders=600, db_path=tmp_path / "revenue.db")
    assert got == truth
