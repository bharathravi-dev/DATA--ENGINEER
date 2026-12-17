# Chapter 10 project

```
project/
├── common.py                     nested FoodRun order events (make_events), events_path(), get_spark()
├── requirements.txt              pyspark 4.0, pyarrow, pandas<3, pytest
├── run_labs.sh                   labs -> results/labs/
├── run_local.sh                  mini project: make_events -> ETL -> tests -> results/mini_project.txt
├── labs/lab_NN_*.py              NN = lesson number
├── pipeline/make_events.py       7 days of JSON Lines with broken lines, empty baskets, new fields
├── pipeline/foodrun_events_etl.py contract, drift_report, silver_orders, silver_order_items, gold_sku_daily
├── tests/                        7 unit tests
├── solutions/solutions.py        answers to 11-exercises.md
└── results/                      real outputs (2026-12-15, PySpark 4.0.5, local[4], UTC)
```
Generated folders (`work/`, `landing/`, `output/`) are git-ignored.
