"""Cloud Composer (managed Airflow on GCP): create a Dataproc cluster, run PySpark, delete the cluster.

⚠️ NOT RUN: needs Airflow with apache-airflow-providers-google and a GCP project. Airflow itself is Chapter 16.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.google.cloud.operators.dataproc import (
    DataprocCreateClusterOperator,
    DataprocDeleteClusterOperator,
    DataprocSubmitJobOperator,
)
from airflow.utils.trigger_rule import TriggerRule

PROJECT, REGION, CLUSTER = "foodrun-data", "asia-south1", "foodrun-daily-{{ ds_nodash }}"

with DAG(
    dag_id="foodrun_daily_dataproc",
    start_date=datetime(2026, 3, 1),
    schedule="30 1 * * *",
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["foodrun", "spark"],
) as dag:
    create = DataprocCreateClusterOperator(
        task_id="create_cluster", project_id=PROJECT, region=REGION, cluster_name=CLUSTER,
        cluster_config={"master_config": {"num_instances": 1, "machine_type_uri": "n2-standard-4"},
                        "worker_config": {"num_instances": 4, "machine_type_uri": "n2-standard-8"},
                        "secondary_worker_config": {"num_instances": 4, "preemptibility": "SPOT"}},
    )
    run = DataprocSubmitJobOperator(
        task_id="build_gold", project_id=PROJECT, region=REGION,
        job={"placement": {"cluster_name": CLUSTER},
             "pyspark_job": {"main_python_file_uri": "gs://foodrun-code/build_gold.py", "args": ["--run-date", "{{ ds }}"]}},
    )
    delete = DataprocDeleteClusterOperator(
        task_id="delete_cluster", project_id=PROJECT, region=REGION, cluster_name=CLUSTER,
        trigger_rule=TriggerRule.ALL_DONE,   # delete even if the job failed, or you pay for an idle cluster
    )
    create >> run >> delete
