"""Lesson 12 reference: triggering Databricks, EMR, Glue, dbt and Kubernetes from Airflow.
⚠️ NOT RUN: needs provider packages and cloud accounts. Kept OUTSIDE dags/ so the local Airflow doesn't try to parse it.
Install providers with the same constraints file, e.g.
  pip install apache-airflow-providers-databricks apache-airflow-providers-amazon apache-airflow-providers-cncf-kubernetes \
      --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.13.txt
Operator names and arguments: ⚠️ VERIFY against the provider docs for the versions you install.
"""
import pendulum
from airflow.providers.amazon.aws.operators.emr import EmrAddStepsOperator
from airflow.providers.amazon.aws.operators.glue import GlueJobOperator
from airflow.providers.amazon.aws.sensors.emr import EmrStepSensor
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from airflow.providers.databricks.operators.databricks import DatabricksRunNowOperator, DatabricksSubmitRunOperator
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

with DAG(dag_id="foodrun_cloud_jobs", schedule="0 3 * * *", start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
         catchup=False, tags=["ch16", "lesson12", "not-run"]) as dag:

    # Databricks: run an existing job (defined in Databricks / Asset Bundles), passing the logical date
    dbx_job = DatabricksRunNowOperator(
        task_id="databricks_silver_orders", databricks_conn_id="databricks_default", job_id=123456,
        job_parameters={"run_date": "{{ ds }}"}, deferrable=True)

    # Databricks: one-off run on a new job cluster
    dbx_submit = DatabricksSubmitRunOperator(
        task_id="databricks_adhoc", databricks_conn_id="databricks_default",
        new_cluster={"spark_version": "16.4.x-scala2.12", "node_type_id": "i3.xlarge", "num_workers": 2},
        notebook_task={"notebook_path": "/Repos/foodrun/jobs/gold_revenue", "base_parameters": {"run_date": "{{ ds }}"}})

    # EMR: add a spark-submit step to a running cluster, then wait for it
    emr_step = EmrAddStepsOperator(
        task_id="emr_spark_step", job_flow_id="{{ var.value.emr_cluster_id }}", aws_conn_id="aws_default",
        steps=[{"Name": "orders_{{ ds_nodash }}", "ActionOnFailure": "CONTINUE",
                "HadoopJarStep": {"Jar": "command-runner.jar",
                                  "Args": ["spark-submit", "--deploy-mode", "cluster",
                                           "s3://foodrun-code/jobs/orders.py", "--run-date", "{{ ds }}"]}}])
    emr_wait = EmrStepSensor(task_id="emr_wait", job_flow_id="{{ var.value.emr_cluster_id }}",
                             step_id="{{ ti.xcom_pull(task_ids='emr_spark_step')[0] }}", deferrable=True)

    # Glue: run a Glue job with arguments
    glue = GlueJobOperator(task_id="glue_ratings", job_name="foodrun-ratings-ingest",
                           script_args={"--run_date": "{{ ds }}"}, wait_for_completion=True, deferrable=True)

    # dbt: simplest form is the CLI (Ch 17); astronomer-cosmos turns each dbt model into its own Airflow task
    dbt_build = BashOperator(task_id="dbt_build",
                             bash_command="cd /opt/foodrun_dbt && dbt build --target prod --vars '{run_date: {{ ds }}}'")

    # Any container on Kubernetes: isolates dependencies per task
    k8s = KubernetesPodOperator(task_id="k8s_quality_checks", name="quality-checks", namespace="data",
                                image="ghcr.io/foodrun/quality-checks:1.4.0", arguments=["--date", "{{ ds }}"],
                                get_logs=True, on_finish_action="delete_pod")

    [dbx_job, emr_step >> emr_wait, glue] >> dbt_build >> k8s
    dbx_submit
