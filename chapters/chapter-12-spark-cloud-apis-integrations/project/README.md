# Chapter 12 project

```
project/
├── common.py                   get_spark() (Delta + SQLite JDBC driver), make_orders_db() (SQLite "OLTP" orders)
├── requirements.txt            pyspark 4.0, delta-spark 4.0, pyarrow, pandas<3, duckdb, pytest
├── run_labs.sh                 labs -> results/labs/ (Spark logs -> work/logs/)
├── run_local.sh                mini project (3 runs) + tests -> results/mini_project.txt
├── api/mock_partner_api.py     local REST API: cursor + page pagination, Bearer auth, 429 rate limit, 503s, latency
├── api/client.py               stdlib client: timeouts, retries with backoff + jitter + Retry-After, cursor iteration
├── labs/lab_NN_*.py            NN = lesson number (submit_job.py / submit_helpers.py are used by lab 03)
├── orchestration/              Databricks job JSON, ADF pipeline, Step Functions ASL, Composer DAG, Glue job (⚠️ NOT RUN)
├── pipeline/foodrun_integrations.py   API + JDBC -> bronze/silver/gold Delta, incremental, idempotent
├── tests/                      7 tests
└── results/                    real outputs (2026-12-15, PySpark 4.0.5, Delta 4.0, local)
```
Generated folders (`work/`) and `*.db` files are git-ignored. The mock API picks a free port each run, so ports in outputs differ.
