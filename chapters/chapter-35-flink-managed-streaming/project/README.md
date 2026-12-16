# Chapter 35 project: FoodRun streaming on Apache Flink

| Service | How it runs | Where |
|---|---|---|
| Apache Flink 2.2.2 | PyFlink mini-cluster inside Python (labs 02–04, 06–07, mini project, solutions) and a Docker session cluster: 1 JobManager + 2 TaskManagers × 2 slots, RocksDB, checkpoints every 5 s (lab 05) | UI http://localhost:8081 |
| Kafka 4.1.1 (KRaft) | Docker, `apache/kafka` image | localhost:9092 (host), kafka:19092 (containers) |
| Postgres 17 | Docker, `wal_level=logical` for CDC | localhost:5433, user/password `foodrun` |
| Connector jars | `infra/jars.sh` from Maven Central: Kafka 5.1.0-2.2, Postgres CDC 3.7.0-2.2, Paimon 2.1.1, Hadoop client 3.4.2 | `jars/` (git-ignored) |

## Run
```bash
python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./run_local.sh            # about 8 minutes
infra/down.sh             # stop and delete the containers and volumes
```
If docker needs sudo: `DOCKER="sudo docker" DOCKER_COMPOSE="sudo docker compose" ./run_local.sh`.

## Files
| Path | What | Result |
|---|---|---|
| common.py | Seeded FoodRun order events (1,049 events, 352 orders, out of order, 19 duplicates, very late events), Kafka and PyFlink helpers | [results/data.txt](results/data.txt) |
| labs/lab_02_datastream_basics.py | key_by + reduce, subtasks per key, execution plan | [results/lab_02_datastream_basics.txt](results/lab_02_datastream_basics.txt) |
| labs/lab_03_event_time_windows.py | Watermarks (5 s vs 10 min), TUMBLE/HOP/CUMULATE, allowed lateness + side output | [results/lab_03_event_time_windows.txt](results/lab_03_event_time_windows.txt) |
| labs/lab_04_state_and_timers.py | KeyedProcessFunction: dedup, SLA timers, state TTL | [results/lab_04_state_and_timers.txt](results/lab_04_state_and_timers.txt) |
| labs/lab_05_checkpoints_exactly_once.py + jobs/orders_pipeline.sql | TaskManager crash, savepoint restore, exactly-once Kafka output | [results/lab_05_checkpoints_exactly_once.txt](results/lab_05_checkpoints_exactly_once.txt) |
| labs/lab_06_sql_joins_changelog.py | Changelog, dedup, interval join, temporal join on Debezium-format events | [results/lab_06_sql_joins_changelog.txt](results/lab_06_sql_joins_changelog.txt) |
| labs/lab_07_cdc_to_paimon.py | Postgres CDC → Paimon primary-key table with live updates and deletes | [results/lab_07_cdc_to_paimon.txt](results/lab_07_cdc_to_paimon.txt) |
| mini_project/foodrun_live_ops.py | One SQL job, three sinks: windows (Kafka), status (Paimon), SLA alerts (Kafka) | [results/mini_project.txt](results/mini_project.txt) |
| solutions/solutions.py | Exercises 1–6, checked against Python | [results/solutions_output.txt](results/solutions_output.txt) |
| tests/ | 8 pytest tests (stack-dependent ones skip if the stack is down) | [results/tests.txt](results/tests.txt) |
| real_cloud/ | AWS MSF, Confluent Cloud, Kubernetes operator versions: **not run here** | |

Lab numbers follow lesson numbers (lab 02 goes with lesson 02). Lesson 01 has no lab.

## Notes
- PyFlink runs Python functions in a separate process and processes records in bundles; labs 03–04 set `python.fn-execution.bundle.size = 1` so watermarks advance per record, like a slowly arriving real stream.
- The Flink containers run as root (`user: "0:0"`) so they can take ownership of the checkpoint volumes. Fine for a laptop, not for production.
- Lab 05's restart time and the number of uncommitted rows vary from run to run; the exactly-once checks don't.
