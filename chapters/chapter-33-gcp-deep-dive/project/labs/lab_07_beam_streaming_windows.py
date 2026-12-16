"""Lab 07: event time, windows, watermarks, triggers and late data in Beam.

TestStream replays a scripted stream: elements with event timestamps, and
watermark moves. The pipeline counts orders per city in 10-minute fixed windows,
fires ON_TIME when the watermark passes the window end, allows 5 minutes of
lateness with a LATE pane for each late element (accumulating mode), and drops
anything later than that.

Times are minutes after 19:00 IST on 2026-12-01 to keep it readable.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from apache_beam import DoFn, ParDo, Pipeline, WindowInto, combiners
from apache_beam.options.pipeline_options import PipelineOptions, StandardOptions
from apache_beam.testing.test_stream import TestStream
from apache_beam.transforms import trigger, window
from apache_beam.transforms.window import TimestampedValue

T0 = 1_796_133_600   # 2026-12-01 19:00 IST as epoch seconds


def at(minute: float) -> int:
    return int(T0 + minute * 60)


def stream() -> TestStream:
    s = TestStream()
    s.add_elements([TimestampedValue(("Pune", 1), at(1)), TimestampedValue(("Pune", 1), at(4)),
                    TimestampedValue(("Chennai", 1), at(6))])
    s.advance_watermark_to(at(9))
    s.add_elements([TimestampedValue(("Pune", 1), at(8))])          # in order, before the window closes
    s.advance_watermark_to(at(10))                                   # window [0,10) fires ON_TIME
    s.add_elements([TimestampedValue(("Pune", 1), at(12))])
    s.advance_watermark_to(at(13))
    s.add_elements([TimestampedValue(("Pune", 1), at(7))])          # 3 min after the window closed: LATE pane
    s.advance_watermark_to(at(16))
    s.add_elements([TimestampedValue(("Pune", 1), at(5))])          # watermark is 16 > 10 + 5: dropped
    s.advance_watermark_to(at(30))                                   # window [10,20) fires
    s.advance_watermark_to_infinity()
    return s


class AppendTo(DoFn):
    """Test sink: append each pane to a file (a list in the driver wouldn't see worker results)."""
    def __init__(self, path: str):
        self.path = path

    def process(self, row):
        with open(self.path, "a") as f:
            f.write(json.dumps(row) + "\n")


class Describe(DoFn):
    def process(self, kv, w=DoFn.WindowParam, pane=DoFn.PaneInfoParam):
        start = (w.start.micros // 1_000_000 - T0) // 60
        end = (w.end.micros // 1_000_000 - T0) // 60
        timing = {0: "EARLY", 1: "ON_TIME", 2: "LATE", 3: "UNKNOWN"}[pane.timing]
        yield (int(start), kv[0], kv[1], timing, f"window 19:{start:02d}-19:{end:02d}")


def main(allowed_lateness_min: int = 5, quiet: bool = False) -> list[tuple]:
    opts = PipelineOptions(["--runner=DirectRunner"])
    opts.view_as(StandardOptions).streaming = True
    sink = Path(tempfile.mkdtemp()) / "panes.jsonl"
    with Pipeline(options=opts) as p:
        (p | stream()
           | WindowInto(window.FixedWindows(10 * 60),
                        trigger=trigger.AfterWatermark(late=trigger.AfterCount(1)),
                        allowed_lateness=allowed_lateness_min * 60,
                        accumulation_mode=trigger.AccumulationMode.ACCUMULATING)
           | combiners.Count.PerKey()
           | ParDo(Describe())
           | ParDo(AppendTo(str(sink))))
    out = [tuple(json.loads(line)) for line in sink.read_text().splitlines()]
    if quiet:
        return sorted(out, key=lambda r: (r[0], r[3] != "ON_TIME", r[1]))
    print("panes emitted (city, count so far, timing):")
    for _start, city, n, timing, label in sorted(out, key=lambda r: (r[0], r[3] != "ON_TIME", r[1])):
        print(f"  {label}  {city:8s} {n}  {timing}")
    print("\nPune 19:00-19:10 really had 5 orders (19:01, 19:04, 19:05, 19:07, 19:08)."
          "\n- ON_TIME pane: 3 (19:01, 19:04, 19:08 arrived before the watermark passed 19:10)"
          "\n- LATE pane: 4 (19:07 arrived when the watermark was 19:13, within 5 min allowed lateness;"
          "\n  accumulating mode re-emits the full count, so the sink must UPSERT, not add)"
          "\n- 19:05 arrived when the watermark was 19:16 (> 19:10 + 5 min): dropped from this window."
          "\nStreaming numbers are provisional; a daily batch job over all data fixes them.")
    return out


if __name__ == "__main__":
    main()
