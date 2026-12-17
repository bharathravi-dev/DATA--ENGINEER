# Chapter 7 project folder

Labs for every lesson, plus the mini project. See [15-mini-project-foodrun-delta-lakehouse.md](../15-mini-project-foodrun-delta-lakehouse.md) for the walkthrough.

## Setup (once)
```bash
cd chapters/chapter-07-lakehouse-delta-lake/project
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Spark labs need Java 17 or 21. On a Mac: brew install openjdk@17
```
The first Spark run downloads the Delta jars from Maven (about 6 MB) and caches them.

## Run
| Command | What it does | Output |
|---|---|---|
| `./run_labs.sh` | All labs (lab 12 takes a couple of minutes) | `results/labs/lab_NN_*.txt` |
| `./run_labs.sh 03 06` | Only labs 03 and 06 | same |
| `./run_local.sh` | The mini project: 3 days → bronze → silver → gold, incident drill, maintenance | `results/run_output.txt` |
| `python labs/lab_14_iceberg.py` | Iceberg lab, no Java needed | printed |

| Lab | Lesson | Needs Java? |
|---|---|---|
| 01 file formats | 01, 02 | No |
| 03 Parquet internals | 03 | No |
| 04 compression | 04 | No |
| 05 why table formats | 05 | Yes |
| 06 transaction log | 06 | Yes |
| 07 time travel | 07 | Yes |
| 08 DML and MERGE | 08 | Yes |
| 09 schema | 09 | Yes |
| 10 OPTIMIZE / VACUUM | 10 | Yes |
| 11 liquid clustering, CDF, DVs | 11 | Yes |
| 12 partitioning | 12 | Yes |
| 14 Iceberg | 14 | No |

`work/`, `lake/` and `data/landing/` are generated and git-ignored. Delete them any time to start fresh.
