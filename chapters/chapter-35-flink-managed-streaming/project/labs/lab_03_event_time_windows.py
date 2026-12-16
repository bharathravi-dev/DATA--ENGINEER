"""Lab 03: event time, watermarks and windows.

Events arrive out of order: most a few seconds late, ~1% minutes late. We count placed orders and
revenue per city in 5-minute event-time windows.

1. Flink SQL TUMBLE window with a 5-second watermark: fast results, very late events are dropped
   (we reproduce exactly which ones in Python)
2. The same with a 10-minute watermark: nothing dropped, but every window closes 10 minutes later
3. HOP (sliding) and CUMULATE windows on the same data
4. DataStream API: 5-second watermark + allowed lateness 5 min + a side output for anything later
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATA, make_events, parse_ts, rows, table_env, write_events  # noqa: E402

WIN = timedelta(minutes=5)


def window_start(dt):
    return dt - timedelta(minutes=dt.minute % 5, seconds=dt.second, microseconds=dt.microsecond)


def simulate(events, wm_delay: timedelta, lateness: timedelta = timedelta(0)):
    """What a single-partition Flink source does: watermark = max event time seen so far - delay.
    An event is dropped if its window (plus allowed lateness) already ended before the watermark."""
    wm = None
    kept, dropped = defaultdict(lambda: [0, 0.0]), []
    for e in events:
        if e["type"] != "placed":
            continue
        t = parse_ts(e["ts"])
        ws = window_start(t)
        if wm is not None and ws + WIN + lateness <= wm + timedelta(milliseconds=1):
            dropped.append(e)
        else:
            kept[(ws, e["city"])][0] += 1
            kept[(ws, e["city"])][1] += e["amount"]
        cand = t - wm_delay
        wm = cand if wm is None or cand > wm else wm
    return kept, dropped


def sql_windows(path: Path, wm: str):
    t = table_env(parallelism=1, jars=())
    t.execute_sql(f"""CREATE TABLE events (
        event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT,
        ts TIMESTAMP(3), WATERMARK FOR ts AS ts - INTERVAL {wm}
    ) WITH ('connector' = 'filesystem', 'path' = 'file://{path}', 'format' = 'json')""")
    res = t.execute_sql("""
        SELECT window_start, city, COUNT(*) AS orders, SUM(amount) AS revenue
        FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '5' MINUTES))
        WHERE type = 'placed'
        GROUP BY window_start, window_end, city""")
    out = {}
    for r in rows(res):
        out[(r[0], r[1])] = [r[2], r[3]]
    hop = rows(t.execute_sql("""
        SELECT window_start, window_end, COUNT(*) FROM TABLE(HOP(TABLE events, DESCRIPTOR(ts), INTERVAL '5' MINUTES, INTERVAL '15' MINUTES))
        WHERE type = 'placed' GROUP BY window_start, window_end"""))
    cum = rows(t.execute_sql("""
        SELECT window_start, window_end, COUNT(*) FROM TABLE(CUMULATE(TABLE events, DESCRIPTOR(ts), INTERVAL '15' MINUTES, INTERVAL '1' HOURS))
        WHERE type = 'placed' GROUP BY window_start, window_end"""))
    return out, hop, cum


def same(flink: dict, py: dict) -> bool:
    norm = {(k[0].replace(tzinfo=None), k[1]): v for k, v in py.items()}
    return set(flink) == set(norm) and all(flink[k][0] == norm[k][0] and abs(flink[k][1] - norm[k][1]) < 0.01 for k in flink)


def datastream_late(path: Path):
    """DataStream window with allowed lateness and a side output for data later than that.
    The stream comes from the SQL table (to_data_stream keeps event time and the SQL watermarks)."""
    from pyflink.common import Time, Types
    from pyflink.datastream import OutputTag
    from pyflink.datastream.functions import ProcessWindowFunction
    from pyflink.datastream.window import TumblingEventTimeWindows
    from pyflink.table import StreamTableEnvironment

    from common import stream_env

    class Count(ProcessWindowFunction):
        def process(self, key, context, elements):
            yield key, context.window().start, len(list(elements))

    env = stream_env(parallelism=1)
    t = StreamTableEnvironment.create(env)
    t.get_config().set("table.local-time-zone", "UTC")
    # Python operators process records in bundles and hold watermarks until a bundle finishes;
    # bundle size 1 makes the demo behave like a real, slowly arriving stream.
    t.get_config().set("python.fn-execution.bundle.size", "1")
    t.execute_sql(f"""CREATE TABLE events (
        event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT,
        ts TIMESTAMP(3), rt AS CAST(ts AS TIMESTAMP_LTZ(3)), WATERMARK FOR rt AS rt - INTERVAL '5' SECOND
    ) WITH ('connector' = 'filesystem', 'path' = 'file://{path}', 'format' = 'json')""")
    row = Types.ROW_NAMED(["event_id", "city", "rt"], [Types.STRING(), Types.STRING(), Types.INSTANT()])
    src = t.to_data_stream(t.sql_query("SELECT event_id, city, rt FROM events WHERE type = 'placed'"))
    late_tag = OutputTag("too-late", row)
    win = (src.key_by(lambda e: e[1], key_type=Types.STRING())
              .window(TumblingEventTimeWindows.of(Time.minutes(5)))
              .allowed_lateness(5 * 60 * 1000)
              .side_output_late_data(late_tag)
              .process(Count(), Types.TUPLE([Types.STRING(), Types.LONG(), Types.INT()])))
    late = win.get_side_output(late_tag)
    four = Types.TUPLE([Types.STRING()] * 4)
    out = list(win.map(lambda r: ("W", r[0], str(r[1]), str(r[2])), four)
               .union(late.map(lambda r: ("L", r[0], r[1], str(r[2].seconds)), four))
               .execute_and_collect("lab03-late"))
    return [r for r in out if r[0] == "W"], [r for r in out if r[0] == "L"]


def main(quiet: bool = False) -> dict:
    events = make_events()
    path = write_events(events, DATA / "lab03" / "events.jsonl")
    res = {}
    f5, hop, cum = sql_windows(path.parent, "'5' SECOND")
    py5, dropped5 = simulate(events, timedelta(seconds=5))
    f10, _, _ = sql_windows(path.parent, "'10' MINUTE")
    py10, dropped10 = simulate(events, timedelta(minutes=10))
    placed = sum(1 for e in events if e["type"] == "placed")
    res["sql5_ok"], res["sql10_ok"] = same(f5, py5), same(f10, py10)
    res["dropped5"], res["dropped10"] = len(dropped5), len(dropped10)
    if not quiet:
        print(f"1) TUMBLE 5 min, watermark = max event time - 5 s: {len(f5)} window rows, "
              f"{sum(v[0] for v in f5.values())} of {placed} placed events counted")
        print(f"   dropped as late: {len(dropped5)} (arrived after their window closed); matches the Python simulation: {res['sql5_ok']}")
        for e in dropped5[:3]:
            print(f"     {e['event_id']} {e['city']:9s} event time {e['ts'][11:19]} arrived {e['delay_s']:.0f} s late")
        first = sorted(f5)[:4]
        print("   first windows: " + "; ".join(f"{k[0].strftime('%H:%M')} {k[1]} {f5[k][0]}" for k in first))
        print(f"2) watermark - 10 min: {sum(v[0] for v in f10.values())} of {placed} counted, dropped {len(dropped10)}; "
              f"matches Python: {res['sql10_ok']}")
        print("   cost: each window is emitted only when the watermark passes its end, i.e. 10 minutes after it closes")
        print(f"3) HOP 15 min every 5 min: {len(hop)} windows (each event counted in 3); "
              f"CUMULATE 15-min steps within 1 hour: {len(cum)} windows")
        print("   " + "; ".join(f"{r[0].strftime('%H:%M')}-{r[1].strftime('%H:%M')} {r[2]}" for r in sorted(cum, key=lambda r: (r[0], r[1]))[:4]))
    wins, late = datastream_late(path.parent)
    py_late = [e for e in simulate(events, timedelta(seconds=5), timedelta(minutes=5))[1]]
    res["late_side_output"] = len(late)
    res["late_ok"] = sorted(r[1] for r in late) == sorted(e["event_id"] for e in py_late)
    updates = len(wins) - len({(r[1], r[2]) for r in wins})
    if not quiet:
        print("4) DataStream: watermark 5 s + allowed lateness 5 min + side output")
        print(f"   {len(wins)} window results, of which {updates} are updated re-fires caused by late events within the 5 min")
        print(f"   {len(late)} events later than that went to the side output instead of being lost; matches Python: {res['late_ok']}")
        for r in late:
            dt = datetime.fromtimestamp(int(r[3]), timezone.utc)
            end = (window_start(dt) + WIN).strftime("%H:%M")
            print(f"     side output: {r[1]} {r[2]:9s} event time {dt:%H:%M:%S} (window ended {end}, plus 5 min lateness)")
    return res


if __name__ == "__main__":
    r = main()
    sys.exit(0 if r["sql5_ok"] and r["sql10_ok"] and r["late_ok"] else 1)
