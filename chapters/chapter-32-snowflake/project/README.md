# Chapter 32 project: Snowflake labs (local) + real Snowflake SQL

Two halves:
1. **Local labs** run on [fakesnow](https://github.com/tekumara/fakesnow), which patches the Snowflake Python connector to run Snowflake SQL on DuckDB, and on Snowpark's `local_testing` mode. No account needed. Every lab checks its answer against Python.
2. **`snowflake_sql/`**: the same ideas as real Snowflake SQL for a 30-day trial account. Not run here (no account in this course's environment).

## Run
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_local.sh          # data, labs 02–09, mini project, solutions, tests (~1 minute; outputs in results/)
```
Expected last lines: `Summary: 6 of 6 exercises check out` and `9 passed`.

## Layout
| Path | What |
|---|---|
| `common.py` | `snowflake()` connection (fakesnow), helpers, and `make_data()` (726 FoodRun orders as JSON order events + customers CSV) |
| `labs/lab_02_loading.py` | Stage, PUT, COPY INTO; second COPY loads 0 files |
| `labs/lab_03_semi_structured.py` | VARIANT paths, FLATTEN; totals checked against Python |
| `labs/lab_04_merge_qualify_scd2.py` | QUALIFY dedupe, rerun-safe MERGE, SCD2 |
| `labs/lab_05_streams_tasks_sim.py` | A stream's offset semantics simulated with a change log (fakesnow has no streams) |
| `labs/lab_06_pruning.py` | Micro-partition pruning and clustering depth, simulated on 200 partitions |
| `labs/lab_07_cost.py` | Credit simulator: sizes, auto-suspend, nightly job |
| `labs/lab_08_rbac_policies.py` | Role hierarchy, row access and masking policies, resolved in Python and checked per user |
| `labs/lab_09_snowpark.py` | Snowpark DataFrames in local testing mode |
| `mini_project/foodrun_on_snowflake.py` | Load → MERGE → late file → rerun → mart, checked against Python |
| `solutions/solutions.py` | Exercises 1–6 |
| `tests/` | 9 pytest tests |
| `snowflake_sql/` | Real Snowflake SQL for a trial account (see its README) |

## What fakesnow can't do (and how the labs handle it)
| Feature | In the labs |
|---|---|
| Streams, tasks | Simulated in Python (lab 05); real SQL in `snowflake_sql/05_*.sql` |
| Time travel `AT`/`BEFORE`, UNDROP | Real SQL only (`09_*.sql`) |
| Roles, masking and row access policies | Modelled in Python (lab 08); real SQL in `08_*.sql` |
| Micro-partitions, Query Profile, credits | Simulated (labs 06 and 07); real queries in `06_*.sql`, `07_*.sql` |
| Cortex AI, Iceberg | Real SQL only (`11_*.sql`) |
