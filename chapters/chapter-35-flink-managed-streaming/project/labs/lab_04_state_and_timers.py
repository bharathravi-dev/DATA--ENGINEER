"""Lab 04: keyed state and timers with a KeyedProcessFunction.

Keyed by order_id, one function does three jobs that SQL alone does awkwardly:
1. Deduplicate: remember which event types this order has seen (MapState) and drop repeats
2. SLA alert: on 'placed', register an event-time timer for placed + 45 min; 'delivered' or
   'cancelled' deletes it; if the timer fires, emit an alert with the last known status
3. State TTL: state expires 3 hours after the last write, so finished orders don't grow state forever
Then compares duplicates and alerts with plain Python.
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATA, make_events, parse_ts, write_events  # noqa: E402

SLA = timedelta(minutes=45)


def flink_run(path: Path):
    from pyflink.common import Time, Types
    from pyflink.datastream.functions import KeyedProcessFunction, RuntimeContext
    from pyflink.datastream.state import MapStateDescriptor, StateTtlConfig, ValueStateDescriptor
    from pyflink.table import StreamTableEnvironment

    from common import stream_env

    class OrderWatch(KeyedProcessFunction):
        def open(self, ctx: RuntimeContext):
            ttl = (StateTtlConfig.new_builder(Time.hours(3))
                   .set_update_type(StateTtlConfig.UpdateType.OnCreateAndWrite)
                   .set_state_visibility(StateTtlConfig.StateVisibility.NeverReturnExpired).build())
            seen = MapStateDescriptor("seen_types", Types.STRING(), Types.BOOLEAN())
            seen.enable_time_to_live(ttl)
            self.seen = ctx.get_map_state(seen)
            last = ValueStateDescriptor("last_status", Types.STRING())
            last.enable_time_to_live(ttl)
            self.last = ctx.get_state(last)
            timer = ValueStateDescriptor("timer_ms", Types.LONG())
            timer.enable_time_to_live(ttl)
            self.timer = ctx.get_state(timer)

        def process_element(self, e, ctx):
            etype, ts_ms = e[2], e[3].seconds * 1000 + e[3].nanos // 1_000_000
            if self.seen.contains(etype):
                yield "duplicate", e[1], e[0]
                return
            self.seen.put(etype, True)
            self.last.update(etype)
            if etype == "placed":
                due = ts_ms + int(SLA.total_seconds() * 1000)
                ctx.timer_service().register_event_time_timer(due)
                self.timer.update(due)
            elif etype in ("delivered", "cancelled") and self.timer.value() is not None:
                due = self.timer.value()
                ctx.timer_service().delete_event_time_timer(due)
                self.timer.clear()
                if ts_ms > due:
                    # The deadline passed in event time, but the watermark hadn't reached it yet when this
                    # event arrived (watermarks advance periodically). Judge by event time, not by luck.
                    yield "alert", e[1], f"{etype} late"

        def on_timer(self, ts, ctx):
            yield "alert", ctx.get_current_key(), self.last.value() or "?"
            self.timer.clear()

    env = stream_env(parallelism=2)
    t = StreamTableEnvironment.create(env)
    t.get_config().set("table.local-time-zone", "UTC")
    t.get_config().set("python.fn-execution.bundle.size", "1")
    t.execute_sql(f"""CREATE TABLE events (
        event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT,
        ts TIMESTAMP(3), rt AS CAST(ts AS TIMESTAMP_LTZ(3)), WATERMARK FOR rt AS rt - INTERVAL '5' SECOND
    ) WITH ('connector' = 'filesystem', 'path' = 'file://{path}', 'format' = 'json')""")
    src = t.to_data_stream(t.sql_query("SELECT event_id, order_id, type, rt FROM events"))
    out = (src.key_by(lambda e: e[1], key_type=Types.LONG())
              .process(OrderWatch(), Types.TUPLE([Types.STRING(), Types.LONG(), Types.STRING()])))
    return list(out.execute_and_collect("lab04"))


def python_expected(events):
    first = {}
    dups = 0
    for e in events:                                   # arrival order: the first copy wins, later copies are duplicates
        k = (e["order_id"], e["type"])
        if k in first:
            dups += 1
        else:
            first[k] = e
    placed = {o: parse_ts(e["ts"]) for (o, t), e in first.items() if t == "placed"}
    alerts = {}
    for o, p in placed.items():
        done = [parse_ts(first[(o, t)]["ts"]) for t in ("delivered", "cancelled") if (o, t) in first]
        if not done or min(done) > p + SLA:
            alerts[o] = done
    return dups, alerts, first


def main(quiet: bool = False) -> dict:
    events = make_events()
    path = write_events(events, DATA / "lab04" / "events.jsonl")
    out = flink_run(path.parent)
    dups = [r for r in out if r[0] == "duplicate"]
    alerts = {r[1]: r[2] for r in out if r[0] == "alert"}
    py_dups, py_alerts, first = python_expected(events)
    never = [o for o, d in py_alerts.items() if not d]
    slow = [o for o, d in py_alerts.items() if d]
    res = {"dups_ok": len(dups) == py_dups, "alerts_ok": set(alerts) == set(py_alerts),
           "dups": len(dups), "alerts": len(alerts)}
    if not quiet:
        print(f"1) {len(events)} events; duplicates dropped by MapState: {len(dups)} (Python: {py_dups}) -> {res['dups_ok']}")
        print(f"2) SLA alerts (not delivered or cancelled within 45 min of being placed): {len(alerts)}; "
              f"same orders as Python: {res['alerts_ok']}")
        print(f"   {len(never)} never delivered (stuck after pickup), {len(slow)} delivered late")
        by_status = {}
        for s in alerts.values():
            by_status[s] = by_status.get(s, 0) + 1
        print(f"   alert raised with status: {dict(sorted(by_status.items()))}")
        print("   ('delivered late' = the delivery arrived after the deadline but before the watermark reached it,"
              " so the timer hadn't fired yet; the function checks event time itself)")
        ex = sorted(slow)[:2]
        for o in ex:
            p = parse_ts(first[(o, 'placed')]['ts'])
            d = parse_ts(first[(o, 'delivered')]['ts'])
            print(f"     order {o}: placed {p:%H:%M}, alert at {p + SLA:%H:%M}, delivered {d:%H:%M} ({(d - p).seconds // 60} min)")
        print("3) every state has TTL 3 h (OnCreateAndWrite, NeverReturnExpired): an order's state is cleaned up "
              "3 hours after its last event even if no 'delivered' ever arrives")
    return res


if __name__ == "__main__":
    r = main()
    sys.exit(0 if r["dups_ok"] and r["alerts_ok"] else 1)
