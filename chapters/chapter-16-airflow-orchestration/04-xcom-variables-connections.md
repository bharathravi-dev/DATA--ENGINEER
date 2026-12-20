# 04: XComs, Variables and Connections

> Tasks run in separate processes, maybe on different machines. They share small values through **XComs**, read configuration from **Variables** and credentials from **Connections**. Used well they keep DAGs clean; used badly (big data in XComs, secrets in code) they cause the classic Airflow incidents.

## What you'll learn
- XComs: TaskFlow return values, `xcom_pull`, Jinja, and size limits
- Variables: JSON values, defaults, env vars, templates
- Connections: URIs/JSON, hooks, env vars and secrets backends
- Jinja templating and the `.sh`/`.bash` gotcha

**DAG:** [project/dags/l04_xcom_variables_connections.py](project/dags/l04_xcom_variables_connections.py) · **Lab:** [project/labs/lab_04_xcom_variables_connections.py](project/labs/lab_04_xcom_variables_connections.py) · output [results/labs/lab_04_xcom_variables_connections.txt](project/results/labs/lab_04_xcom_variables_connections.txt)

---

## 1. Lab output
```
Variable foodrun_cities=['Pune', 'Chennai', 'Mumbai'] min_order_amount=50.0 not_set_anywhere='fallback'
count_orders got cfg from XCom, counted 146 valid orders for 2026-03-02
Connection foodrun_warehouse: conn_type=duckdb ...
classic PythonOperator pulled n=146, cities=['Pune', 'Chennai', 'Mumbai']
BashOperator (Jinja): orders=146 min=50 ds=2026-03-02
config.return_value = {'cities': ['Pune', 'Chennai', 'Mumbai'], 'min_amount': 50.0}
count_orders.return_value = 146
GET /variables -> 0 entries      (they came from environment variables, not the DB)
```

## 2. XComs
```python
@task
def config(): return {"cities": [...], "min_amount": 50.0}     # pushed as XCom 'return_value'
@task
def count_orders(cfg: dict): ...                                # TaskFlow pulls it for you
n = count_orders(config())                                      # also creates the dependency

def classic_pull(ti, **_): ti.xcom_pull(task_ids="count_orders")          # classic operators
"{{ ti.xcom_pull(task_ids='count_orders') }}"                             # in templates
```
- Stored in the metadata DB (JSON-serialized). Keep them **small**: ids, counts, file paths, row counts. Pass data through storage (S3/ADLS/GCS, tables) and send the path.
- Need bigger values? Configure an **object storage XCom backend** (Airflow 3 ships one in the common.io provider) so XComs above a threshold go to S3/GCS and only a reference is stored ⚠️ VERIFY config names.

## 3. Variables
```bash
export AIRFLOW_VAR_FOODRUN_CITIES='["Pune", "Chennai", "Mumbai"]'     # env var: AIRFLOW_VAR_<NAME>
```
```python
Variable.get("foodrun_cities", deserialize_json=True)
Variable.get("not_set_anywhere", default="fallback")
"{{ var.value.min_order_amount }}"  /  "{{ var.json.foodrun_cities }}"     # templates: read at run time
```
Read Variables **inside tasks or templates**, not at the DAG file's top level (that hits the backend on every parse). Lookup order: secrets backend → environment variables → metadata DB.

## 4. Connections
```bash
export AIRFLOW_CONN_FOODRUN_WAREHOUSE="duckdb:///path/to/warehouse.duckdb"          # URI form
export AIRFLOW_CONN_FS_DEFAULT='{"conn_type": "fs", "extra": {"path": "/"}}'       # JSON form
```
```python
c = BaseHook.get_connection("foodrun_warehouse")      # conn_type, host, login, password, schema, port, extra
```
Operators and **hooks** take a `*_conn_id` and read credentials themselves (`PostgresHook(postgres_conn_id=...)`, `S3Hook(aws_conn_id=...)`). In production put connections and variables in a **secrets backend**: AWS Secrets Manager / SSM, GCP Secret Manager, Azure Key Vault, HashiCorp Vault (`[secrets] backend = ...`). Never commit credentials in DAG code.

## 5. Jinja templating
Templated fields (`bash_command`, `sql`, many operator args) are rendered just before the task runs, with `ds`, `ds_nodash`, `logical_date`, `data_interval_start/end`, `params`, `var`, `conn`, `ti`, `macros` available.

**Gotcha seen in the lab:** the first version wrote to a file ending in `.txt.bash`; Airflow treated the whole `bash_command` as a **template file name** (it ends in `.bash`) and failed with `TemplateNotFound`. Values of templated fields ending in an extension listed in `template_ext` (`.sh`, `.bash` for BashOperator, `.sql` for SQL operators) are loaded as files. Add a space at the end or rename.

## 6. Interview answer
> "XComs pass small metadata between tasks through the metadata DB: TaskFlow does it through return values. Large data goes to object storage and only the path goes through XCom. Variables hold configuration and Connections hold credentials; both should come from a secrets backend in production, and should be read inside tasks or templates, not at parse time."

---

**Next:** [05: Sensors and Deferrable Operators](05-sensors-deferrable.md)
