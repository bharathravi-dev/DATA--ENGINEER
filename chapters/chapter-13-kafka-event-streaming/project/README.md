# Chapter 13 project

```
project/
├── kafka/start_cluster.sh       downloads Apache Kafka 4.1.1 once, formats + starts 3 KRaft nodes (brokers 9092-9094)
├── kafka/stop_cluster.sh        stops them (--clean deletes work/kafka-data)
├── common.py                    admin/producer/consumer helpers, recreate_topic, describe, watermarks, stop_node, cli()
├── requirements.txt             confluent-kafka, fastavro, pytest
├── run_labs.sh                  labs -> results/labs/ (starts the cluster if needed)
├── run_local.sh                 mini project + tests -> results/mini_project.txt
├── labs/lab_NN_*.py             NN = lesson number
├── pipeline/order_events.py     mini project: producer, consumer group workers with offsets stored in SQLite, DLQ
├── tests/                       5 tests (1 needs the cluster; skipped if it isn't running)
└── results/                     real outputs (2026-12-15, Kafka 4.1.1, 3 local nodes)
```
`work/` (Kafka binaries, data, logs, SQLite files) is git-ignored. Topic ids, timestamps and some partition numbers differ between runs.
