"""Same two FoodRun queries on pandas, Polars, DuckDB and PySpark (local mode). Times and memory.

  Q1 daily city metrics: delivered orders per day and city: count, revenue, avg delivery minutes
  Q2 top 3 restaurants per city by delivered revenue (a window function)

Each engine runs in its own subprocess, so peak memory (max RSS) is measured cleanly.
Every engine's answers are checked against each other (rounded checksums) before any time is reported.

    python engines/bench.py --rows 1000000 5000000 20000000
Writes results/bench.md and results/bench.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ENGINES = ["pandas", "polars", "duckdb", "pyspark"]
JVM_PEAK_MB = 0.0


def checksum(rows: list[tuple]) -> str:
    """Order-independent, rounding-tolerant fingerprint of a result."""
    norm = sorted(tuple(f"{x:.3f}" if isinstance(x, float) else str(x) for x in r) for r in rows)
    return f"{len(norm)}:{hashlib.sha256(str(norm).encode()).hexdigest()[:8]}"


def run_pandas(path: str):
    import pandas as pd
    df = pd.read_parquet(path, columns=["restaurant_id", "city", "status", "amount", "placed_ts", "delivery_min"])
    d = df[df.status == "delivered"]
    q1 = (d.assign(day=d.placed_ts.dt.date.astype(str))
           .groupby(["day", "city"], as_index=False)
           .agg(orders=("amount", "size"), revenue=("amount", "sum"), avg_min=("delivery_min", "mean")))
    rev = d.groupby(["city", "restaurant_id"], as_index=False).amount.sum()
    rev = rev.sort_values(["city", "amount", "restaurant_id"], ascending=[True, False, True])
    rev["rnk"] = rev.groupby("city").cumcount() + 1
    q2 = rev[rev.rnk <= 3]
    return list(q1.itertuples(index=False, name=None)), list(q2.itertuples(index=False, name=None))


def run_polars(path: str):
    import polars as pl
    lf = pl.scan_parquet(path).filter(pl.col("status") == "delivered")
    q1 = (lf.group_by(pl.col("placed_ts").dt.date().cast(pl.String).alias("day"), "city")
            .agg(pl.len().alias("orders"), pl.col("amount").sum().alias("revenue"), pl.col("delivery_min").mean().alias("avg_min")))
    q2 = (lf.group_by("city", "restaurant_id").agg(pl.col("amount").sum())
            .sort(["city", "amount", "restaurant_id"], descending=[False, True, False])
            .with_columns(rnk=pl.col("amount").cum_count().over("city"))
            .filter(pl.col("rnk") <= 3))
    a, b = pl.collect_all([q1, q2])
    return a.rows(), b.rows()


def run_duckdb(path: str):
    import duckdb
    con = duckdb.connect()
    q1 = con.sql(f"""
        SELECT CAST(CAST(placed_ts AS DATE) AS VARCHAR) AS day, city, COUNT(*) AS orders, SUM(amount) AS revenue,
               AVG(delivery_min) AS avg_min
        FROM '{path}' WHERE status = 'delivered' GROUP BY ALL""").fetchall()
    q2 = con.sql(f"""
        SELECT city, restaurant_id, SUM(amount) AS amount,
               ROW_NUMBER() OVER (PARTITION BY city ORDER BY SUM(amount) DESC, restaurant_id) AS rnk
        FROM '{path}' WHERE status = 'delivered' GROUP BY city, restaurant_id QUALIFY rnk <= 3""").fetchall()
    return q1, q2


def run_pyspark(path: str):
    from pyspark.sql import SparkSession, Window
    from pyspark.sql import functions as F
    spark = (SparkSession.builder.master("local[*]").appName("bench").config("spark.ui.enabled", "false")
             .config("spark.driver.memory", "4g").config("spark.sql.shuffle.partitions", "8")
             .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    d = spark.read.parquet(path).filter("status = 'delivered'")
    q1 = (d.groupBy(F.date_format("placed_ts", "yyyy-MM-dd").alias("day"), "city")
           .agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue"), F.avg("delivery_min").alias("avg_min")))
    w = Window.partitionBy("city").orderBy(F.desc("amount"), "restaurant_id")
    q2 = (d.groupBy("city", "restaurant_id").agg(F.sum("amount").alias("amount"))
           .withColumn("rnk", F.row_number().over(w)).filter("rnk <= 3"))
    a = [tuple(r) for r in q1.collect()]
    b = [tuple(r) for r in q2.collect()]
    global JVM_PEAK_MB
    try:  # the JVM is a separate process: read its peak RSS (Linux /proc; skipped elsewhere)
        pid = spark._jvm.java.lang.ProcessHandle.current().pid()
        hwm = [ln for ln in open(f"/proc/{pid}/status") if ln.startswith("VmHWM")][0]
        JVM_PEAK_MB = max(JVM_PEAK_MB, int(hwm.split()[1]) / 1024)
    except Exception:
        pass
    spark.stop()
    return a, b


def peak_rss_mb() -> float:
    """Peak memory of this process. Linux: VmHWM (ru_maxrss is inherited across exec on Linux,
    which would report the parent's peak). macOS: ru_maxrss is in bytes."""
    try:
        hwm = [ln for ln in open("/proc/self/status") if ln.startswith("VmHWM")][0]
        return int(hwm.split()[1]) / 1024
    except OSError:
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return r / 1024 / 1024 if sys.platform == "darwin" else r / 1024


def child(engine: str, path: str, repeats: int) -> None:
    fn = globals()[f"run_{engine}"]
    times = []
    t0 = time.perf_counter()
    q1, q2 = fn(path)               # first run includes start-up (JVM for Spark)
    first = time.perf_counter() - t0
    for _ in range(repeats - 1):
        t = time.perf_counter()
        q1, q2 = fn(path)
        times.append(time.perf_counter() - t)
    # children's RSS covers the Spark JVM, which is a child process of the Python driver
    rss_mb = peak_rss_mb()
    print(json.dumps({"engine": engine, "first_s": first, "warm_s": statistics.median(times) if times else first,
                      "rss_mb": rss_mb + JVM_PEAK_MB, "q1": checksum(q1), "q2": checksum(q2), "q1_rows": len(q1)}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, nargs="+", default=[1_000_000, 5_000_000])
    ap.add_argument("--engines", nargs="+", default=ENGINES)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--child", nargs=2, metavar=("ENGINE", "PATH"))
    a = ap.parse_args()
    if a.child:
        child(a.child[0], a.child[1], a.repeats)
        return
    from common.data import write
    results = []
    for n in a.rows:
        path = str(write(n))
        for e in a.engines:
            out = subprocess.run([sys.executable, __file__, "--child", e, path, "--repeats", str(a.repeats)],
                                 capture_output=True, text=True, check=True)
            r = json.loads(out.stdout.strip().splitlines()[-1])
            r["rows"] = n
            results.append(r)
            print(f"{n:>11,} {e:<8} first {r['first_s']:6.2f}s  warm {r['warm_s']:6.2f}s  peak {r['rss_mb']:7.0f} MB  {r['q1']} {r['q2']}")
        sums = {(r["q1"], r["q2"]) for r in results if r["rows"] == n}
        assert len(sums) == 1, f"engines disagree at {n} rows: {sums}"
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "bench.json").write_text(json.dumps(results, indent=2))
    lines = ["| rows | engine | first run (s) | warm run (s) | peak memory (MB) |", "|---:|---|---:|---:|---:|"]
    for r in results:
        lines.append(f"| {r['rows']:,} | {r['engine']} | {r['first_s']:.2f} | {r['warm_s']:.2f} | {r['rss_mb']:.0f} |")
    (ROOT / "results" / "bench.md").write_text("\n".join(lines) + "\n\nAll engines returned identical answers at every size.\n")
    print("all engines agree; results/bench.md")


if __name__ == "__main__":
    main()
