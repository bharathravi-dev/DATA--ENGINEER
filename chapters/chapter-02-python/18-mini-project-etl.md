# 18: Mini Project: A Production-Style ETL Pipeline ⭐

> This project brings together everything in Chapter 2 (files, validation, errors, logging, dataclasses, generators, config, CLI, SQL, testing) in **one small, real pipeline**. The code lives in [project/](project/) and uses **only the standard library**, so it runs anywhere Python 3.9+ is installed.
>
> It's deliberately small (about 450 lines of pipeline code plus 275 lines of tests), but it's structured the way production pipelines are. Put it on GitHub with a README and it becomes a portfolio piece that shows you write maintainable, tested code.

---

## 1. The problem

Every day, a source system drops two files:
- `orders.csv`: **messy** order records (duplicates, empty and invalid amounts, a wrong date format, an unknown customer, inconsistent status casing)
- `customers.json`: **nested** customer records (with missing keys)

**Requirements:**
1. Load valid customers and orders into a database (`warehouse.db`, SQLite).
2. **Never crash on a bad row**: quarantine it in `rejects.csv` with a human-readable reason.
3. **Stop the load** if too many rows are bad (more than the `reject_threshold`), because that means something broke upstream.
4. Be **idempotent**: rerunning the same file must not create duplicates; a changed row must update.
5. Write a **run summary** (counts, status, duration) for monitoring.
6. Configurable through a config file plus env vars; runnable from the CLI with `--dry-run`.
7. Covered by **automated tests**.

---

## 2. Architecture

```
                 ┌────────────── config.json (+ ETL_* env vars) ───────────────┐
                 ▼                                                              │
 customers.json ──► extract.read_customers ──► known customer ids ──┐           │
                                                                     ▼           │
 orders.csv ──► extract.read_csv_rows ──► transform.transform_orders ──► clean rows ──► load.upsert_* ──► warehouse.db
   (generator: one row at a time)          (validate + dedupe, pure)    │                (one transaction)   │
                                                                         └─► rejects ──► rejects.csv       ▼
                                                                                              load.quality_checks
                                                         run summary ──► output/run_summary.json (atomic write)
```
| Module | Responsibility | Chapter 2 concepts used |
|---|---|---|
| [`etl/config.py`](project/etl/config.py) | Load and validate config; env overrides; resolve paths | Dataclasses (09), config layering (11), custom exceptions (08), pathlib (07) |
| [`etl/extract.py`](project/etl/extract.py) | Read raw rows (CSV as a generator) and flatten nested JSON | Files and formats (07), generators (10), dict `.get` (04) |
| [`etl/transform.py`](project/etl/transform.py) | Validate, normalize, quarantine, dedupe. **Pure functions.** | Functions (05), strings (06), dates (12), error collection (08) |
| [`etl/load.py`](project/etl/load.py) | Upserts in one transaction, data quality checks, rejects CSV, atomic summary | sqlite3 + parameterized SQL (14), context managers (10) |
| [`etl/pipeline.py`](project/etl/pipeline.py) | Orchestration, logging, CLI, exit codes | logging (08), argparse (11), try/finally (08) |
| [`tests/`](project/tests/) | 25 unit and integration tests | pytest, fixtures, `tmp_path`, parametrize (16) |

---

## 3. Run it

```bash
cd chapters/chapter-02-python/project
python3 -m etl.pipeline --config config.json
```
**Actual output** (on the practice data):
```text
2026-11-29 22:18:33,250 INFO    etl: run ce709172 started (dry_run=False)
2026-11-29 22:18:33,251 INFO    etl.extract: read 5 customers from customers.json
2026-11-29 22:18:33,257 INFO    etl: orders: read=12 clean=8 rejected=3 duplicates_removed=1
2026-11-29 22:18:33,257 WARNING etl: rejected line 11 (order_id=9): amount is empty
2026-11-29 22:18:33,257 WARNING etl: rejected line 12 (order_id=10): order_date has an unexpected format: '25/03/2026'
2026-11-29 22:18:33,257 WARNING etl: rejected line 13 (order_id=11): amount is not an integer: '12a'; customer_id 9 does not exist
2026-11-29 22:18:33,262 INFO    etl: run ce709172 finished: status=success loaded=8 in 0.011s
```
**Outputs** (in `project/output/`, which is gitignored):

`rejects.csv`: the quarantine, with every reason for each row:
```text
line,order_id,customer_id,order_date,amount,status,errors
11,9,5,2026-03-25,,PENDING,amount is empty
12,10,2,25/03/2026,1500,DELIVERED,order_date has an unexpected format: '25/03/2026'
13,11,9,2026-03-27,12a,DELIVERED,amount is not an integer: '12a'; customer_id 9 does not exist
```
`run_summary.json`: for monitoring and alerting:
```json
{
  "run_id": "d9360411",
  "started_at": "2026-11-29T16:48:33.341564+00:00",
  "dry_run": false,
  "rows_read": 12,
  "rows_clean": 8,
  "rows_rejected": 3,
  "duplicates_removed": 1,
  "reject_rate": 0.25,
  "rows_loaded": 8,
  "status": "success",
  "finished_at": "2026-11-29T16:48:33.354094+00:00",
  "seconds": 0.012
}
```
Query the database (the numbers match Chapter 1's SQL results):
```bash
sqlite3 output/warehouse.db "SELECT status, COUNT(*), SUM(amount) FROM orders GROUP BY status;"
```
```text
CANCELLED|1|7000
DELIVERED|6|166200
SHIPPED|1|7000
```

### Try the failure modes
```bash
python3 -m etl.pipeline --config config.json                  # run it AGAIN → still 8 orders (idempotent)
python3 -m etl.pipeline --config config.json --dry-run        # validates and writes rejects/summary, but no DB writes
ETL_REJECT_THRESHOLD=0.2 python3 -m etl.pipeline --config config.json
#   ERROR   etl: data quality failure: reject rate 25.0% exceeds threshold 20%   → exit code 1, nothing loaded
python3 -m etl.pipeline --config missing.json                 # config error → exit code 2
ETL_LOG_LEVEL=DEBUG python3 -m etl.pipeline --config config.json
```
**Exit codes matter:** schedulers (Airflow, cron, Databricks Jobs) mark a task as failed when the process exits with a non-zero code. That's how a data quality failure turns into an alert.

### Run the tests
```bash
cd chapters/chapter-02-python/project
python3 -m pip install pytest        # inside a venv (file 01)
python3 -m pytest -v
```
```text
tests/test_pipeline.py ..........                                        [ 40%]
tests/test_transform.py ...............                                  [100%]
============================== 25 passed in 0.33s ==============================
```

---

## 4. Code walkthrough: the key design decisions

### 4.1 Validation collects every error (not just the first)
[`transform.clean_order`](project/etl/transform.py) checks each field and appends messages to a list, so one reject row explains **all** its problems (order 11 has a bad amount **and** an unknown customer). Whoever fixes the source data sees everything at once.
```python
errors: list[str] = []
order_id = parse_int(row.get("order_id"), "order_id", errors, minimum=1)
amount = parse_int(row.get("amount"), "amount", errors, minimum=0)
...
if errors:
    return None, errors
```

### 4.2 Pure transform functions → easy tests
`transform.py` never touches files, the database or the clock. Its tests just pass in lists of dicts and check the result: no setup, and they run in milliseconds. **Separating I/O from logic is the most important design habit in this project.**

### 4.3 Dedupe on the business key: the last occurrence wins
```python
by_id[record["order_id"]] = record     # a later row with the same id replaces the earlier one
```
In real feeds, a later row for the same key usually means an update. In a lakehouse you'd decide "latest" by an `updated_at` column (Chapter 1's `ROW_NUMBER() … ORDER BY updated_at DESC`).

### 4.4 Generators for extraction
`read_csv_rows` yields one row at a time, so the pipeline's memory use stays the same for 12 rows or 12 million (except for the dedupe dict, which holds the clean rows; a real large-scale job would stage the data in a database or use Spark).

### 4.5 One transaction, upserts and quality checks
[`load.connect`](project/etl/load.py) is a context manager: everything inside commits together, or rolls back together. The quality checks run **inside** the transaction, so a failed check means **nothing** is committed. That's the same all-or-nothing guarantee Delta Lake gives a Spark job.
```python
with connect(config.db_path) as conn:
    upsert_customers(conn, customers)
    upsert_orders(conn, result.clean, loaded_at)
    problems = quality_checks(conn)
    if problems:
        raise DataQualityError("; ".join(problems))   # → rollback
```
`INSERT … ON CONFLICT(order_id) DO UPDATE` makes reruns safe (idempotent) and applies changed rows. It's the SQLite version of `MERGE` (Chapter 1, file 12).

### 4.6 The summary is always written, even on failure
The `finally:` block in `run()` writes `run_summary.json` with `status: failed` and the error message. A monitoring job can alert on it. It's written **atomically** (temp file + rename), so a reader never sees half a file.

### 4.7 Config: fail fast on typos
`PipelineConfig.from_file` rejects unknown keys (`reject_treshold` → error), missing required keys, and thresholds outside 0–1, **before** any data is touched. Env vars (`ETL_LOG_LEVEL`, `ETL_REJECT_THRESHOLD`, `ETL_DB_PATH`) override the file, which is how you'd configure the same code for dev vs prod.

---

## 5. What the tests cover

| Test | Proves |
|---|---|
| `test_parse_int` (6 cases), `test_parse_date` (4 cases) | Messy values are handled with clear errors |
| `test_clean_order_collects_all_errors` | Every problem is reported |
| `test_transform_orders_dedupes_and_quarantines` | Duplicates are removed, rejects keep their line numbers, the reject rate is right |
| `test_transform_orders_last_duplicate_wins` | Update semantics |
| `test_rerun_is_idempotent` | Running twice doesn't duplicate rows |
| `test_changed_source_row_is_updated` | The upsert applies changes |
| `test_high_reject_rate_fails_and_loads_nothing` | The threshold stops the load; no DB is written; the summary says failed |
| `test_dry_run_writes_no_database` | `--dry-run` is safe |
| `test_unknown_customer_is_rejected` | Referential integrity |
| `test_config_errors`, `test_env_var_overrides_config` | Config validation and layering |
| `test_practice_data_end_to_end` | The real messy files give exactly 8 clean / 3 rejected / 1 duplicate, with the correct revenue |

---

## 6. Extend it (do these to make it your own portfolio project)

| Level | Extension | Skills practised |
|---|---|---|
| ⭐ | Accept `dd/mm/yyyy` as a second date format through config, and add a test showing order 10 is now loaded | Config, tests |
| ⭐ | Add a `products.csv` load with its own validation | Reusing the patterns |
| ⭐⭐ | Process **several files** from a `landing/` folder and move each to `archive/` or `error/` after processing | pathlib, shutil, idempotency |
| ⭐⭐ | Track **processed files** in a control table so the same file is never loaded twice | State management (the Auto Loader idea) |
| ⭐⭐ | Add an extractor that reads the paginated API pages (file 13), behind the same interface as the CSV reader | Abstract base classes (09), dependency injection |
| ⭐⭐ | Swap SQLite for PostgreSQL (Chapter 1's database) using psycopg + a `--db-url` option | Drivers (14), config |
| ⭐⭐⭐ | Write the clean data as **Parquet** partitioned by `order_date` (pyarrow) | Formats (07), partitioning |
| ⭐⭐⭐ | Rewrite `transform_orders` in **PySpark** (the cheat sheet in file 15) and compare the outputs | The bridge to the course |
| ⭐⭐⭐ | Add GitHub Actions CI running ruff + pytest on every push | CI (16) |
| ⭐⭐⭐ | Schedule it with **Airflow** (a DAG with a `run_date` parameter) after Phase 3 | Orchestration |

---

## 7. How to talk about this project in an interview

> "I built a small but production-style ingestion pipeline in Python. It reads a messy CSV and nested JSON, validates every row, and quarantines bad records with reasons instead of failing. It stops the load if the reject rate crosses a configurable threshold. The load is idempotent: upserts on the business key, all in one transaction, with post-load data quality checks such as orphan detection. Every run writes a summary with counts and status for monitoring. Transformations are pure functions, so I have 25 pytest tests, including an end-to-end test on the real messy file. It's configurable through JSON plus env vars and exits non-zero on failure, so a scheduler can alert on it."

Be ready for these follow-ups: *"How would this scale to 100 GB?"* (Spark; staging tables; partitioning) · *"What if two runs happen at once?"* (locks or a single-writer orchestration; Delta's optimistic concurrency) · *"How do you handle schema changes?"* (validate the header against the expected columns; alert on new or missing columns).

**Next:** [19-exercises.md](19-exercises.md)
