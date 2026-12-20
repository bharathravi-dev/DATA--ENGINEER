# 13: Managed Airflow: MWAA, Cloud Composer, Astronomer

> Running Airflow yourself means operating a scheduler, a database, workers, upgrades and security. Most teams pay a cloud service to do it. Know what each one manages and what stays your job.

## What you'll learn
- AWS MWAA, GCP Cloud Composer, Astronomer (Astro), Azure options
- How DAGs are deployed to each
- What stays your responsibility

---

## 1. Comparison
| | AWS MWAA | GCP Cloud Composer | Astronomer (Astro) |
|---|---|---|---|
| Runs on | AWS-managed (Fargate/ECS based) | GKE (Composer 3: managed GKE) | Astronomer's cloud (AWS/GCP/Azure) or your VPC |
| DAG deployment | Upload to an S3 bucket (`dags/`, `requirements.txt`, `plugins.zip`) | Upload to the environment's GCS bucket (`dags/`) | `astro deploy` from a project (Docker image) or Git-based deploys |
| Executor | Celery (managed workers, autoscaling) | Celery on GKE (Composer 3 hides it) | Celery or Kubernetes, per-deployment |
| Secrets | AWS Secrets Manager / SSM backend | Secret Manager backend | Astro env vars, any secrets backend |
| Airflow 3 | ⚠️ VERIFY current version support | ⚠️ VERIFY (Composer 3) | First to support new versions |
| Local dev | `aws-mwaa-local-runner` Docker image | `composer-dev` CLI / local Airflow | `astro dev start` (Docker) |

**Azure:** "Workflow Orchestration Manager" in Azure Data Factory (managed Airflow) was retired in favour of Apache Airflow jobs in **Microsoft Fabric** ⚠️ VERIFY. Many Azure shops run Astronomer or Airflow on AKS, or use ADF/Fabric pipelines and Databricks Workflows instead.

## 2. Still your job
- DAG code quality, tests (DAG integrity tests in CI, like `project/tests/test_dags.py`), idempotency.
- Dependencies: Python packages must be compatible with the environment's Airflow version and constraints.
- Sizing: environment class/worker counts, pools, concurrency.
- Cost: environments bill per hour even when idle.
- Upgrades: you choose when; test DAGs against the new version first (Airflow 2 → 3 is a real migration: imports, `execution_date`, SubDAGs, SLAs).
- Observability: logs (CloudWatch/Cloud Logging), alerting, lineage (OpenLineage provider, Ch 20).

## 3. Alternatives you'll hear about
Dagster (asset-centric, strong typing and testing), Prefect (Python-first, dynamic flows), Databricks Workflows/Lakeflow Jobs (orchestration inside Databricks), ADF/Fabric pipelines, AWS Step Functions, Kestra. Airflow is still the most common in job descriptions; the concepts (DAGs, idempotency, backfills, sensors) carry over.

## 4. Interview answer
> "MWAA, Composer and Astronomer run the scheduler, workers, database and upgrades; I deploy DAGs to a bucket or as an image and keep secrets in the cloud secrets manager. I'm still responsible for DAG quality, dependency compatibility, sizing and cost, and testing upgrades. For a Databricks-only stack I might use Databricks Workflows instead, and Airflow when orchestrating across many systems."

---

**Next:** [14: Mini Project: Operating the FoodRun Daily Pipeline](14-mini-project-foodrun-daily.md)
