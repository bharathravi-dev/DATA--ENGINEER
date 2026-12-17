# Chapter 9 project: labs, mini project, tests, solutions

```
project/
├── common.py                 FoodRun data (same seed = same numbers as the lessons) + get_spark()
├── requirements.txt          pyspark 4.0, pyarrow, pandas<3, pytest
├── run_labs.sh               run labs, save output to results/labs/
├── run_local.sh              mini project: landing files -> ETL -> tests, saved to results/mini_project.txt
├── labs/                     lab_NN_*.py, NN = lesson number
├── pipeline/
│   ├── make_landing.py       7 daily CSVs with planted duplicates, late updates and broken rows
│   └── foodrun_etl.py        the ETL (pure DataFrame functions + run())
├── tests/                    conftest.py (Spark fixture) + 7 unit tests
├── solutions/solutions.py    runnable answers to 16-exercises.md
└── results/                  real outputs from 2026-12-15 (PySpark 4.0.5, local[4], UTC)
```

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt       # needs Java 17 or 21: brew install openjdk@17
./run_labs.sh                         # or ./run_labs.sh 04
./run_local.sh
python -m pytest -q tests             # 7 passed
python solutions/solutions.py
```

Generated folders (`work/`, `landing/`, `output/`) are git-ignored.

> `pandas` is pinned below 3 because PySpark 4.0.5's `assertDataFrameEqual` fails to import with pandas 3.x.
