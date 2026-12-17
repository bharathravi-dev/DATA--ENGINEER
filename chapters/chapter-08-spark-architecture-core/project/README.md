# Chapter 8 project folder

## Setup (once)
```bash
cd chapters/chapter-08-spark-architecture-core/project
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # pyspark 4.0
# Java 17 or 21 is needed. On a Mac: brew install openjdk@17
```

## Run
| Command | What it does | Output |
|---|---|---|
| `./run_labs.sh` | All labs (about 2 minutes) | `results/labs/lab_NN_*.txt` |
| `./run_labs.sh 05` | One lab | same |
| `./run_local.sh` | Mini project: `spark-submit` four ways | `results/run_output.txt` |

| Lab | Lesson |
|---|---|
| lab_02_architecture | 02, 03 |
| lab_04_lazy_dag | 04 |
| lab_05_jobs_stages_tasks | 05 |
| lab_06_catalyst | 06 |
| lab_08_rdd_basics | 08, 09 |
| lab_09_reducebykey_vs_groupbykey | 09 |
| lab_10_broadcast_accumulators | 10 |
| lab_11_rdd_vs_dataframe | 11 |

The labs read stage metrics from Spark's monitoring REST API (`common.py: ui_api`), the same numbers the Spark UI shows at http://localhost:4040. Times depend on your machine; plans and counts don't. `work/` is generated and git-ignored.
