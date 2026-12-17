# Chapter 14 project: Structured Streaming & CDC

Labs and the mini project for [Chapter 14](../README.md).

```
project/
  kafka.sh                 start/stop the Chapter 13 Kafka cluster (3 brokers, localhost:9092-9094)
  common.py                get_spark (Delta + Kafka connector), fresh(), recreate_topic(), send()
  labs/lab_01..12_*.py     one lab per lesson
  pipeline/cdc.py          SourceDB (SQLite + change log), Debezium envelopes, apply_cdc_batch (MERGE by LSN)
  pipeline/foodrun_streaming.py   mini project: bronze/silver/gold + CDC dimension, verified against ground truth
  cdc/debezium-postgres.json      real Debezium connector config (NOT RUN)
  tests/                   6 pytest tests (no Kafka needed)
  results/                 outputs from 2026-12-15
  run_labs.sh, run_local.sh
  work/                    checkpoints, Delta tables, SQLite files (git-ignored, safe to delete)
```

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # Java 17+ required for Spark and Kafka
./kafka.sh start
./run_labs.sh                            # all labs -> results/labs/
./run_local.sh                           # tests + mini project -> results/mini_project.txt
./kafka.sh stop
```
Tested with pyspark 4.0.5, delta-spark 4.0, confluent-kafka 2.16, Kafka 4.1.1, Java 21. `pandas<3` because pyspark 4.0's test helpers break on pandas 3.

Each lab deletes and recreates its own topics and `work/` folders, so labs can be rerun in any order. If a lab hangs at start, check Kafka is up (`./kafka.sh start`).
