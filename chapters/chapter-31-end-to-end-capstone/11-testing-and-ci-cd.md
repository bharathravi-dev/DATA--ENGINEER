# 11: Testing and CI/CD

> Three layers of tests, each catching what the others can't, and a CI script that runs the fast ones on every change.

**Code:** [project/tests/](project/tests/), [project/ci/run_ci.sh](project/ci/run_ci.sh), [project/ci/github-actions.yml](project/ci/github-actions.yml).

---

## 1. The test pyramid for this platform
| Layer | Where | Count | Needs | Catches |
|---|---|---|---|---|
| Unit | `tests/test_silver.py`, `test_quality_and_api.py` | 10 | Spark local + Delta, no Docker | Wrong MERGE logic, SCD2 bugs, time zones, retry/paging bugs |
| Data (dbt) | `warehouse/models/**/schema.yml`, `warehouse/tests/` | 15 + 11 models | The built warehouse | Duplicates, orphans, broken SCD2, rollup drift |
| End-to-end | `tests/test_e2e.py` (`-m e2e`) | 3 | Stack up + a demo run | Every Postgres order is in the warehouse with the same status; current city matches; latest gate passed |
| Drills | `ops/drills.py` | 3 | Stack up | Replay safety, outage recovery |

Unit tests build tiny Debezium messages by hand:
```python
first = [cdc("c", None, order(1, "placed"), 10), cdc("u", None, order(1, "delivered"), 20),
         cdc("c", None, order(2, "placed"), 11), cdc("d", order(2, "placed"), None, 21)]
merge_type1(spark, changes(first), path, "order_id")
merge_type1(spark, changes(first), path, "order_id")                                   # replay
merge_type1(spark, changes([cdc("u", None, order(1, "placed"), 5)]), path, "order_id")  # stale change
assert rows == [(1, "delivered")]
```

## 2. CI on every pull request
```
$ ./ci/run_ci.sh
== lint (ruff)                                    All checks passed!
== unit tests (pytest, Spark local + Delta)       10 passed, 3 deselected
== dbt parse (models, tests and refs are valid)   dbt parse ok
== Airflow DAG imports and has the expected tasks tasks: ['bronze_api', 'bronze_kafka', 'dashboard', 'dbt_build', 'publish', 'quality', 'silver']
== docker compose file is valid                   compose ok
CI passed
```
About a minute, no Docker needed. The Airflow check uses Airflow's own venv (`AIRFLOW_PYTHON=...`), because Airflow pins many libraries.

## 3. The GitHub Actions workflow
`ci/github-actions.yml` (copy it to `.github/workflows/` at the repo root):
| Job | When | Does |
|---|---|---|
| `fast` | Every PR touching the chapter | Python 3.12 + Java 21, installs requirements and Airflow, runs `run_ci.sh` |
| `e2e` | After merge to `main` | `infra/up.sh`, `run_demo.sh 2`, `pytest -m e2e`, uploads `results/`, tears down |

## 4. CD: shipping changes safely
| What changes | How it's deployed |
|---|---|
| DAG file | Synced to the Airflow DAGs folder or bucket (git-sync, `gsutil rsync`, MWAA S3 sync) after CI |
| Pipeline code | Built into a wheel or Docker image, version-tagged; DAG pins the version |
| dbt models | `dbt build --select state:modified+` in CI against a staging target (slim CI), then prod job |
| Schema changes | Backward-compatible first (add columns), backfill, then switch readers; never rename in place |
| Infra | Terraform plan in the PR, apply on merge (Ch 19) |

## Check yourself
1. Which layer would catch a MERGE that ignores the LSN guard? Which would catch a join that duplicates orders?
2. Why isn't the e2e job run on every PR?
3. What is "slim CI" in dbt and why does it matter at 500 models?

---

**Next:** [12: Observability and Failure Drills](12-observability-and-failure-drills.md)
