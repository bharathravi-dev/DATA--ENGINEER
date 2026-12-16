# Running the DAG in Airflow 3

Airflow pins many libraries, so give it its own virtualenv and point it at the
capstone's Python for the tasks:

```bash
python3 -m venv ~/venv-airflow && source ~/venv-airflow/bin/activate
PYV=$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
pip install "apache-airflow==3.4.1" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-${PYV}.txt"

export AIRFLOW_HOME=~/airflow-capstone
export AIRFLOW__CORE__DAGS_FOLDER=$PWD/orchestration/dags
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export FOODRUN_PYTHON=$PWD/.venv/bin/python          # the capstone venv runs the tasks
airflow db migrate

airflow dags test foodrun_platform 2026-12-09        # one run, in the foreground
airflow standalone                                   # or the full UI on http://localhost:8080
```
A real run of `airflow dags test` is saved in [../results/airflow_dags_test.txt](../results/airflow_dags_test.txt).
