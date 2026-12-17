"""Lesson 04: XComs (TaskFlow return values, xcom_pull, Jinja), Variables and Connections from environment variables."""
from urllib.parse import unquote

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG, BaseHook, Variable, task

import foodrun_lib as lib

DAG_ID = "l04_xcom_variables_connections"

with DAG(dag_id=DAG_ID, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson04"]) as dag:

    @task
    def config():
        cities = Variable.get("foodrun_cities", deserialize_json=True)       # from AIRFLOW_VAR_FOODRUN_CITIES
        min_amt = float(Variable.get("min_order_amount"))
        missing = Variable.get("not_set_anywhere", default="fallback")
        lib.note(DAG_ID, f"Variable foodrun_cities={cities} min_order_amount={min_amt} not_set_anywhere={missing!r}")
        return {"cities": cities, "min_amount": min_amt}                      # -> XCom 'return_value'

    @task
    def count_orders(cfg: dict, **ctx):
        day = ctx["ds"]
        lib.make_landing(day, cities=cfg["cities"], n_per_city=50)
        n = sum(len(lib.validate(lib.read_csv(lib.LANDING / day / f"orders_{c}.csv"), cfg["min_amount"])[0]) for c in cfg["cities"])
        lib.note(DAG_ID, f"count_orders got cfg from XCom, counted {n} valid orders for {day}")
        return n

    def classic_pull(ti, **_):
        n = ti.xcom_pull(task_ids="count_orders")                               # classic operator pulls explicitly
        cfg = ti.xcom_pull(task_ids="config")
        lib.note(DAG_ID, f"classic PythonOperator pulled n={n}, cities={cfg['cities']}")

    def connection_info(**_):
        c = BaseHook.get_connection("foodrun_warehouse")                        # from AIRFLOW_CONN_FOODRUN_WAREHOUSE
        lib.note(DAG_ID, f"Connection foodrun_warehouse: conn_type={c.conn_type} host={c.host!r} uri=...{unquote(c.get_uri())[-32:]}")

    n = count_orders(config())
    pull = PythonOperator(task_id="classic_pull", python_callable=classic_pull)
    templ = BashOperator(task_id="jinja_templates", bash_command=(
        "echo \"orders={{ ti.xcom_pull(task_ids='count_orders') }} min={{ var.value.min_order_amount }} ds={{ ds }}\" "
        f">> $FOODRUN_HOME/lab_notes/{DAG_ID}_bash.txt"))
    conn = PythonOperator(task_id="connection_info", python_callable=connection_info)
    n >> [pull, templ, conn]
