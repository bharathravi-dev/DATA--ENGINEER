# Chapter 23 project: production scenarios, reproduced

| File | What |
|---|---|
| [common.py](common.py) | local Spark 4 + Delta session, FoodRun order generator, timing, stage metrics from the Spark REST API |
| [labs/](labs/) | numbered by scenario: 01 rerun after partial failure · 02 schema evolution · 03 late data · 04 backfill · 05 slow job (skew, small files) · 06 OOM · 07 duplicates · 08 small files · 09 cloud cost · 10 full vs incremental · 12 wrong dashboard numbers (scenario 11, deployment, uses Ch 19) |
| [tests/test_scenarios.py](tests/test_scenarios.py) | 6 tests: schema classification, dedup rule, fast labs, and a Spark smoke test (marked `spark`) |
| [solutions/solutions.py](solutions/solutions.py) | checked solutions for exercises 2, 5, 8, 13, 17 |
| [labs/more_*.py](labs/) | Part 2 scenarios (DuckDB/pandas/delta-rs, no Spark): 01 Kafka lag · 03 cost spike · 04 reconciliation · 05 DST bug · 07 backfill collision · 08 API rate limits · 11 silent schema change · 12 zero rows · 13 out-of-order CDC · 14 rollback · 16 late dimension (`run_more_labs.sh`, `requirements-more.txt`) |
| [results/](results/) | outputs from the run on 2026-12-15; Part 2 outputs in `results/more/` |

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./run_labs.sh          # all labs -> results/labs/ (Spark/Ivy logs -> work/logs/), ~12 minutes
./run_labs.sh 07       # one lab
./run_local.sh         # fast tests + solutions; --all includes the Spark smoke test
pip install -r requirements-more.txt && ./run_more_labs.sh   # Part 2 labs -> results/more/
```
Spark needs Java 17 or 21. The first Spark run downloads the Delta Lake jars from Maven Central.
Labs write Delta tables under `work/` (git-ignored, safe to delete).
