# Chapter 15 project: NoSQL

Labs and the mini project for [Chapter 15](../README.md).

```
project/
  cassandra/start_cluster.sh [1|3]   download Cassandra 5.0.9 into work/ and start 1 or 3 local nodes (127.0.0.1-3)
  cassandra/stop_cluster.sh [--clean]
  common.py                          driver session helpers, nodetool(), stop_node(), start_nodes()
  labs/lab_02..05_*.py               one lab per lesson (lesson 01 has no lab)
  pipeline/order_tracking.py         mini project
  tests/                             5 pytest tests (2 need Cassandra running, skipped otherwise)
  results/                           outputs from 2026-12-15
  run_labs.sh, run_local.sh
  work/                              Cassandra binaries and node data (git-ignored)
```
Tested with Cassandra 5.0.9 on Java 21 (with `-Djava.security.manager=allow`, added by the script), cassandra-driver 3.30, mongomock 4.3, fakeredis 2.41.

cqlsh: `work/apache-cassandra-5.0.9/bin/cqlsh 127.0.0.1` (worked with Python 3.13 here; if your Python is unsupported, `pip install cqlsh`). Node status: `CASSANDRA_CONF=work/node1/conf work/apache-cassandra-5.0.9/bin/nodetool -p 7199 status`.

Each node uses ~1 GB RAM (512 MB heap). Node logs: `work/node<N>/logs/system.log`.
