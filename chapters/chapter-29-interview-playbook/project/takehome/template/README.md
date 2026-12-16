# Take-home: FoodRun daily city revenue

## Problem
Build a pipeline that turns raw FoodRun order exports (`orders_*.csv`, messy) and a restaurant
list (`restaurants.json`) into a clean table `daily_city_revenue(day, city, orders, revenue)`.

## Assumptions
- `order_id` is the business key. The same order can appear in several files; the row with the latest `updated_at` wins.
- Amounts are in INR. Rows with a missing or negative amount, or an unparseable timestamp, are bad rows. They go to `quarantine` with a reason; they are not dropped silently.
- Days are calendar days in Asia/Kolkata. Raw timestamps are UTC.
- Orders for an unknown restaurant are kept, with city `UNKNOWN`.

## How to run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make sample     # writes sample_data/ (3 files, with duplicates and bad rows on purpose)
make run        # builds out/foodrun.duckdb
make test       # 6 tests
```

## Design
```
sample_data/*.csv ──► load (all files, with file name) ──► validate ──┬─► quarantine
restaurants.json ──────────────────────────────────────────────────┐ └─► dedupe (latest updated_at)
                                                                    └──► enrich city ──► daily_city_revenue
```
- **Idempotent:** every run rebuilds both output tables from all input files inside one transaction, so a rerun gives the same result. At larger scale I'd switch to an incremental `MERGE` keyed on `order_id` (see "What I'd do next").
- **Engine:** DuckDB. One file, no server, fast SQL on CSV. The same SQL ports to Spark or a warehouse.

## Data quality
| Check | Action |
|---|---|
| amount null or < 0 | quarantine, reason `bad_amount` |
| timestamp not parseable | quarantine, reason `bad_timestamp` |
| duplicate order_id | keep latest `updated_at` |
| unknown restaurant | keep, city = `UNKNOWN`, counted in the run log |
| row counts | the log prints raw = clean + quarantined + duplicates removed |

## Sample output
See `sample_output.txt` (produced by `make run` on the sample data).

## Trade-offs
- I chose full rebuild over incremental because the data is small and a full rebuild is simpler and rerun-safe. It costs O(all files) per run.
- DuckDB, not Spark: a laptop handles this volume, and the reviewer can run it in seconds.

## What I'd do next
1. Incremental loads: track processed files, then `MERGE` into the target.
2. Orchestrate with Airflow, one run per day, with backfill.
3. Add freshness and volume alerts.
4. Partition the output by day if it lands in a lake.
