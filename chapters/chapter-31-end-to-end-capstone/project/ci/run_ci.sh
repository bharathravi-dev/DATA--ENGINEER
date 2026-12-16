#!/usr/bin/env bash
# What CI runs on every pull request. Fast (no Docker, no Kafka): lint, unit tests,
# dbt parse, DAG import, compose file check. The full end-to-end run is a separate,
# slower job (see ci/github-actions.yml) that starts the stack.
set -euo pipefail
cd "$(dirname "$0")/.."
step() { printf "\n== %s\n" "$1"; }

step "lint (ruff)"
ruff check .

step "unit tests (pytest, Spark local + Delta)"
python -m pytest -q -p no:warnings tests -m "not e2e"

step "dbt parse (models, tests and refs are valid)"
(cd warehouse && DO_NOT_TRACK=1 dbt parse --profiles-dir . --quiet && echo "dbt parse ok")

step "Airflow DAG imports and has the expected tasks"
AF_PY="${AIRFLOW_PYTHON:-python}"        # Airflow lives in its own venv
if "$AF_PY" -c "import airflow" 2>/dev/null; then
  "$AF_PY" - <<'PY'
from airflow.models import DagBag
bag = DagBag("orchestration/dags")
assert not bag.import_errors, bag.import_errors
dag = bag.get_dag("foodrun_platform")
print("tasks:", sorted(dag.task_ids))
assert len(dag.task_ids) == 7
PY
else
  echo "airflow not found: set AIRFLOW_PYTHON=~/venv-airflow/bin/python to run this step"
fi

step "docker compose file is valid"
if command -v docker >/dev/null && docker compose version >/dev/null 2>&1; then
  ${DOCKER_COMPOSE:-docker compose} config -q && echo "compose ok"
else
  echo "docker not available: skipped"
fi
echo -e "\nCI passed"
