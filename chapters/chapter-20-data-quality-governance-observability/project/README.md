# Chapter 20 project: data quality, governance and observability

Labs and the mini project for [Chapter 20](../README.md).

```
project/
  common.py                 FoodRun sample data with injected problems (generate()), DuckDB views (con())
  quality.py                warn / drop / fail rules engine with quarantine (DLT model)
  catalog.py                mini catalog: PII classification, column lineage via sqlglot, tag propagation, impact analysis
  pii.py                    masking, keyed hashing, tokenisation, envelope encryption (AES-GCM)
  monitors.py               JSON logging, freshness, volume anomalies, SLO reports, alert routing
  sql/                      four SQL models used for lineage (stg_*, mart_*)
  checks/                   gx_orders_daily_suite.json (written by lab 02), soda/orders.yml
  labs/lab_01..08_*.py      labs numbered by lesson topic (lab 08 covers lessons 09 and 10)
  mini_project.py           the reliable daily pipeline
  tests/test_dq.py          7 pytest tests
  solutions/solutions.py    checks for exercises 5, 11, 14, 18, 20
  results/                  outputs from 2026-12-15
  work/                     generated data, Delta tables, lineage events (git-ignored)
```
Tested with Python 3.13, great_expectations 1.25.0, soda-core(-duckdb) 3.5.6, duckdb 1.0.0 (pinned by soda-core-duckdb), pandas 3.1, pyarrow 26, deltalake 1.7.0, cryptography 51, openlineage-python 1.56, sqlglot 30.40, prometheus_client 0.26.

The keys and the hashing pepper in this project are generated or hard-coded for the lab only. In real systems they come from AWS KMS / Secrets Manager, Azure Key Vault or GCP KMS.
