# Chapter 31 project: FoodRun Orders Platform

CDC + clickstream + REST API → Kafka → Spark Structured Streaming → Delta Lake (bronze/silver) → dbt marts → quality gate → dashboard, run by Airflow, tested in CI, with failure drills. Everything runs on one laptop.

## Run it
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # Java 17+ needed for Spark; Docker for the stack
./infra/up.sh                          # Postgres + Kafka + Kafka Connect (Debezium), connector registered
./run_demo.sh 7                        # 7 business days: app writes → pipeline runs → e2e tests (≈10 min)
open results/foodrun_ops_dashboard.html
python ops/drills.py replay            # and cdc-outage, api-outage
./ci/run_ci.sh                         # lint, unit tests, dbt parse, DAG import, compose check
./infra/down.sh                        # stop and delete the stack's data
```
First run downloads the Debezium plugin and Spark's Kafka/Delta jars from Maven Central.

## Layout
| Path | What | Lesson |
|---|---|---|
| `docker-compose.yml`, `infra/`, `connect/` | Postgres (logical WAL), Kafka 4.1 KRaft, Kafka Connect + Debezium 3.7 | 02 |
| `source/` | Schema, simulated app, clickstream producer, partner ratings API | 03 |
| `pipeline/bronze_stream.py` | Kafka → Delta bronze, `availableNow` | 04 |
| `pipeline/ingest_api.py` | Paged, rate-limited API → bronze with watermark | 05 |
| `pipeline/silver.py` | CDC MERGE, SCD2, dedupe, quarantine | 06 |
| `pipeline/publish.py`, `warehouse/` | Parquet snapshots + dbt project (11 models, 15 tests) | 07 |
| `pipeline/quality.py` | Blocking quality gate | 08 |
| `pipeline/run.py`, `orchestration/` | Local runner and the Airflow 3 DAG | 09 |
| `dashboard/` | Operations dashboard (HTML) | 10 |
| `tests/`, `ci/`, `ruff.toml`, `pytest.ini` | Unit, e2e, CI script, GitHub Actions workflow | 11 |
| `pipeline/alerts.py`, `ops/drills.py`, `docs/runbook.md` | Alerts, drills, runbook | 12 |
| `docs/architecture.md`, `docs/adr/` | Design doc with Mermaid diagram, 4 ADRs | 01, 14 |
| `solutions/` | Code-checked exercise answers, write-audit-publish | 15–16 |
| `results/` | Outputs from the last full run (committed so you can read them without running) | |

## Settings and secrets
`config/settings.yaml` holds paths, topics and SLAs. Secrets come from environment variables: `FOODRUN_PG_DSN`, `KAFKA_BOOTSTRAP`, `RATINGS_API_URL`, `RATINGS_API_TOKEN`, `SLACK_WEBHOOK_URL`. The local defaults (`foodrun/foodrun`, `local-dev-token`) are for this laptop stack only.
