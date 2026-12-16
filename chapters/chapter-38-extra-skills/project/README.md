# Chapter 38 project: extra skills labs

```bash
./run_local.sh          # everything, about 2-3 minutes after the first install
BIG=1 ./run_local.sh    # also benchmark 20M rows (needs ~8 GB free RAM, mostly for pandas)
.venv/bin/python -m pytest -q    # 17 tests
```

| Folder | What | Lesson |
|---|---|---|
| `common/data.py` | FoodRun orders Parquet at any size (`--rows 5000000`) | 01, 02 |
| `scala/` | `FoodRunDaily.scala`, `FoodRunDailyJava.java`, `build.sbt`, `build.sh` (no sbt needed), `compare_outputs.py` | 01 |
| `engines/bench.py` | pandas vs Polars vs DuckDB vs PySpark, answers checked by checksum, peak memory | 02 |
| `engines/arrow_interop.py` | Moving data through Arrow vs CSV | 02 |
| `compliance/` | `pci.py` (Luhn, masking, token vault), `hipaa.py` (Safe Harbor, k-anonymity), `audit_log.py` (hash chain, SoD), `lab.py` | 04 |
| `orchestrators/` | Dagster assets + check, Prefect flow with retries, SQLMesh project + demo | 05 |
| `ingestion/` | Messy Excel/CSV/fixed-width generator, parsers, SFTP pull with a local asyncssh server | 06 |
| `mini_project/foodrun_partner_intake.py` | The mini project | 07 |
| `solutions/solutions.py` | Exercises 1-6, self-checking | 09 |
| `results/` | Real outputs quoted in the lessons | |

Scala/Java needs a JDK 17 or 21 and [coursier](https://get-coursier.io/) (or run the `.scala` file with `scala-cli`). `run_local.sh` skips that step if they are missing.

Generated files (`data/`, `scala/classes/`, `scala/out/`, `.prefect/`) are ignored by git.
