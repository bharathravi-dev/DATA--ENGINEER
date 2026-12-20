# 12: Triggering Databricks, EMR, Glue and dbt from Airflow

> In most companies Airflow doesn't process data itself. It starts Spark jobs on Databricks or EMR, Glue jobs, dbt builds and containers, waits for them (deferrably) and handles the order, retries and alerts.

## What you'll learn
- Provider packages and connections for cloud services
- Operators for Databricks, EMR, Glue, dbt and Kubernetes
- Passing the logical date to jobs, and waiting efficiently

**Reference DAG (⚠️ NOT RUN, needs cloud accounts):** [project/dags_examples/cloud_and_dbt_triggers.py](project/dags_examples/cloud_and_dbt_triggers.py), kept outside `dags/` so the local Airflow doesn't parse it.

---

## 1. Providers
Integrations ship as separate packages: `apache-airflow-providers-databricks`, `-amazon`, `-google`, `-microsoft-azure`, `-cncf-kubernetes`, `-snowflake`, `-dbt-cloud`, `-slack`... Install them with the same constraints file. Each brings hooks, operators, sensors, triggers and connection types.

## 2. The patterns
| Target | Operator (provider) | Notes |
|---|---|---|
| Databricks job | `DatabricksRunNowOperator(job_id=..., job_parameters={"run_date": "{{ ds }}"}, deferrable=True)` | Job defined in Databricks (Asset Bundles, Ch 18/19); Airflow passes the date |
| Databricks one-off | `DatabricksSubmitRunOperator(new_cluster=..., notebook_task=...)` | Ephemeral job cluster |
| Databricks Workflows inside Airflow | `DatabricksWorkflowTaskGroup` | Several notebooks as one Databricks job run ⚠️ VERIFY |
| EMR | `EmrAddStepsOperator` + `EmrStepSensor`, `EmrServerlessStartJobOperator`, `EmrCreateJobFlowOperator` | Steps are spark-submit commands (Ch 12) |
| Glue | `GlueJobOperator(job_name=..., script_args={"--run_date": "{{ ds }}"})` | |
| dbt Core | `BashOperator("dbt build ...")`, or **Astronomer Cosmos** (`DbtTaskGroup`) to render each model as a task | Ch 17 |
| dbt Cloud | `DbtCloudRunJobOperator` | |
| Any container | `KubernetesPodOperator`, `@task.kubernetes`, ECS/Cloud Run operators | Isolated dependencies |
| Warehouses | `SQLExecuteQueryOperator(conn_id=...)`, `SnowflakeSqlApiOperator`, `BigQueryInsertJobOperator` | |

## 3. Good practice
- **Pass the logical date** as a job parameter; the job processes that partition (idempotent, backfillable).
- **Deferrable** waits for long jobs (`deferrable=True`): no worker slot during a 2-hour Spark job.
- Keep job definitions versioned with the job code (Databricks Asset Bundles, Glue job IaC, dbt project); Airflow references them by id/name.
- Credentials via connections from a secrets backend; IAM roles / workload identity instead of keys where possible.
- Pass small results (row counts, run URLs) back via XCom for quality gates and alerts.

## 4. Interview answer
> "Airflow orchestrates; Spark, Glue and dbt do the processing. I use provider operators like DatabricksRunNowOperator, EmrAddStepsOperator or GlueJobOperator with the logical date as a parameter and deferrable waits, dbt through Cosmos or the dbt Cloud operator, and KubernetesPodOperator for anything with special dependencies."

---

**Next:** [13: Managed Airflow: MWAA, Cloud Composer, Astronomer](13-managed-airflow.md)
