# Chapter 11 project

```
project/
├── common.py               get_spark(), orders_df() (4M rows, optional skew), restaurants_df(),
│                           measure() / show(): metrics from the Spark UI REST API
├── requirements.txt        pyspark 4.0, pyarrow, pandas<3, pytest
├── run_labs.sh             labs -> results/labs/
├── run_local.sh            mini project -> results/mini_project.txt
├── labs/lab_NN_*.py        NN = lesson number
├── pipeline/daily_report.py  baseline (six mistakes) vs tuned report, best of 2 runs, outputs compared
└── results/                real outputs (2026-12-15, PySpark 4.0.5, local[4], 4 cores, Java 21)
```
Generated folders (`work/`, `output/`) are git-ignored.

`measure(spark, label, action)` runs `action()` and reads the stages it created from `http://localhost:4040/api/v1/...`: wall time, stages, tasks, input, shuffle write, spill, and the slowest stage's median/max task time. That's the same data the Stages tab shows, so you can compare the printed line with the UI.
