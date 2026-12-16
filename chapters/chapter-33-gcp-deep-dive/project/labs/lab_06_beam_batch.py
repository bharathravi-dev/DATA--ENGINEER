"""Lab 06: an Apache Beam batch pipeline (the code Dataflow runs), on the DirectRunner.

orders.jsonl (+3 broken lines)
  -> parse (good rows / dead letters as a tagged side output)
  -> delivered orders only
  -> revenue per (IST order date, city)  with CombinePerKey
  -> JSON lines out, dead letters to their own file

The same file runs on Dataflow with --runner=DataflowRunner --project ... --region ...
--temp_location gs://... (see gcp_real/dataflow_run.sh). Checked against pandas.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apache_beam as beam  # noqa: E402
import pandas as pd  # noqa: E402
from apache_beam.options.pipeline_options import PipelineOptions  # noqa: E402

from common import OUT, make_data, order_total, write_data  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


class Parse(beam.DoFn):
    DEAD = "dead"

    def process(self, line: str):
        try:
            o = json.loads(line)
            o["total"] = round(sum(i["qty"] * i["price"] for i in o["items"]), 2)
            o["order_date"] = datetime.fromisoformat(o["placed_at"]).astimezone(IST).date().isoformat()
            yield o
        except (ValueError, KeyError, TypeError) as e:
            yield beam.pvalue.TaggedOutput(self.DEAD, json.dumps({"raw": line[:200], "error": type(e).__name__}))


def run(src: Path, out_dir: Path) -> None:
    opts = PipelineOptions(["--runner=DirectRunner"])
    with beam.Pipeline(options=opts) as p:
        parsed = (p | "Read" >> beam.io.ReadFromText(str(src))
                    | "Parse" >> beam.ParDo(Parse()).with_outputs(Parse.DEAD, main="good"))
        (parsed.good
         | "Delivered" >> beam.Filter(lambda o: o["status"] == "delivered")
         | "Key" >> beam.Map(lambda o: ((o["order_date"], o["city"]), (o["total"], 1)))
         | "Sum" >> beam.CombinePerKey(lambda vals: tuple(map(sum, zip(*vals, strict=True))) if vals else (0, 0))
         | "Format" >> beam.Map(lambda kv: json.dumps({"order_date": kv[0][0], "city": kv[0][1],
                                                        "revenue": round(kv[1][0], 2), "orders": kv[1][1]}))
         | "Write" >> beam.io.WriteToText(str(out_dir / "daily_city"), file_name_suffix=".jsonl",
                                          shard_name_template=""))
        (parsed.dead | "WriteDead" >> beam.io.WriteToText(str(out_dir / "dead_letters"), file_name_suffix=".jsonl",
                                                          shard_name_template=""))


def main() -> dict:
    orders = make_data()
    src = write_data(orders)
    with src.open("a") as f:                     # what real feeds contain
        f.write('{"order_id": 9999, "items": [\n')                      # truncated JSON
        f.write('{"order_id": 9998, "status": "delivered"}\n')          # missing fields
        f.write("not json at all\n")
    out_dir = OUT / "beam"
    out_dir.mkdir(parents=True, exist_ok=True)
    run(src, out_dir)

    got = pd.read_json(out_dir / "daily_city.jsonl", lines=True).sort_values(["order_date", "city"])
    dead = (out_dir / "dead_letters.jsonl").read_text().splitlines()
    print(f"dead letters: {len(dead)}")
    for d in dead:
        print("   ", d)
    print("\nrevenue per IST day and city (first 8 rows):")
    print(got.head(8).to_string(index=False))

    df = pd.DataFrame([{**o, "total": order_total(o)} for o in orders if o["status"] == "delivered"])
    df["order_date"] = pd.to_datetime(df.placed_at).dt.tz_convert("Asia/Kolkata").dt.date.astype(str)
    exp = df.groupby(["order_date", "city"]).agg(revenue=("total", "sum"), orders=("total", "size")).reset_index()
    m = got.merge(exp, on=["order_date", "city"], suffixes=("", "_pd"))
    ok = len(m) == len(exp) == len(got) and (m.revenue - m.revenue_pd).abs().max() < 0.01 and (m.orders == m.orders_pd).all()
    print(f"\n{len(got)} rows; total ₹{got.revenue.sum():,.2f} from {got.orders.sum()} delivered orders; "
          f"matches pandas: {ok}")
    return {"rows": len(got), "dead": len(dead), "revenue": round(float(got.revenue.sum()), 2), "ok": bool(ok)}


if __name__ == "__main__":
    main()
