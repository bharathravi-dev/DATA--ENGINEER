# Chapter 19: DevOps for Data (CI/CD, Docker, Terraform) ➕

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-19-devops-for-data-cicd-docker-terraform) (Phase 3, not in the course ➕).
> Previous: [Chapter 18: Cloud Platform](../chapter-18-cloud-platforms/README.md) · Next: [Chapter 20: Data Quality, Governance & Observability](../chapter-20-data-quality-governance-observability/README.md)
>
> **Before you start:** Finish Ch 18 and Ch 16. Needs Docker and Terraform.

## Why this chapter matters
- **Senior data engineers ship, not just write code.** Interviews ask how your pipeline gets from a pull request to production, and how you'd keep prod safe.
- **Most outages are change-related**: untested dependency upgrades, console edits, a deploy that differed from what was tested. CI/CD and infrastructure as code are the fix.
- **Every modern data platform is deployed this way**: images for jobs, Terraform for buckets and workspaces, bundles or DAG deploys for jobs, pipelines with approvals.

## How this chapter is organised
Everything runs **locally**: Docker builds and runs the FoodRun ETL image, Compose runs it with Postgres, Terraform creates the data lake on the moto AWS emulator (from Ch 18), and a small runner executes the CI workflow's steps. Things that need a real cluster, workspace or CI service (Kubernetes apply, Databricks deploy, GitHub/Azure DevOps runs, OIDC) are checked offline and marked ⚠️ NOT RUN. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-docker-images-containers.md](01-docker-images-containers.md) ⭐⭐ | Images, layers, multi-stage builds, non-root, build secrets, running with volumes and env | lab 01 | 1 hr |
| [02-docker-compose.md](02-docker-compose.md) ⭐ | Services, healthchecks, networks, volumes, secrets, profiles; local Kafka/Airflow stacks | lab 02 | 1 hr |
| [03-kubernetes-awareness.md](03-kubernetes-awareness.md) | Pods, Deployments, Jobs, CronJobs, Services, requests/limits, policy checks, Spark/Airflow on K8s | lab 03 | 45 min |
| [04-ci-cd-github-actions-azure-devops.md](04-ci-cd-github-actions-azure-devops.md) ⭐⭐ | Workflows, jobs, service containers, permissions, environments, OIDC; Azure DevOps mapping | lab 04 | 1.5 hrs |
| [05-databricks-asset-bundles.md](05-databricks-asset-bundles.md) ⭐ | databricks.yml, targets, dev vs prod mode, variables, CLI and CI deploys | lab 05 | 45 min |
| [06-terraform-basics.md](06-terraform-basics.md) ⭐⭐ | Providers, resources, plan/apply, remote state, idempotency, drift, locking | lab 06 | 1.5 hrs |
| [07-terraform-modules-environments.md](07-terraform-modules-environments.md) ⭐ | Modules, env layouts, validation, partial destroy, prevent_destroy; Azure + Databricks workspace | lab 07 | 1 hr |
| [08-environment-strategy.md](08-environment-strategy.md) ⭐⭐ | dev/test/prod, build once, config vs code, secrets, branching, gates, rollback, schema changes | | 45 min |
| [09-mini-project-release-pipeline.md](09-mini-project-release-pipeline.md) ⭐⭐ | **Mini project:** lint → build → integration → security gates → deploy dev → approval → prod → reproducible rerun | project | 2 hrs |
| [10-exercises.md](10-exercises.md) | 22 exercises | | |
| [11-solutions.md](11-solutions.md) | Solutions (4 checked by a script) | | |
| [12-interview-questions.md](12-interview-questions.md) | 25 interview questions + rapid-fire | | |
| [13-practice-plan-and-checklist.md](13-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

## How to use this chapter
1. Install **Docker** (Docker Desktop, OrbStack or Colima on a Mac) and **Terraform ≥ 1.10** (`brew install hashicorp/tap/terraform`). kubectl is optional (`brew install kubectl`).
2. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. `./run_labs.sh` runs the 7 labs (about 6 minutes; labs 06–07 start the moto emulator on :5000 and spend most of the time on Terraform), or `./run_labs.sh 04` for one.
4. `./run_local.sh` runs the tests, the solution checks and the release pipeline (stops at the approval, then approves).
5. Afterwards: `docker compose -f compose/docker-compose.yml down -v` if a lab was interrupted, and stop moto with `pkill -f "moto_server"` (or close the terminal).

## Where this connects
| Earlier | Later |
|---|---|
| Ch 2: Python packaging and pytest; Ch 3: Git and shell | Ch 20: data tests and contracts as CI gates, observability after deploy |
| Ch 8–12: Spark jobs to containerize and deploy | Ch 22: deployment and environments in system design answers |
| Ch 13–16: Kafka, streaming, Airflow (compose stacks, KubernetesPodOperator) | Ch 23: production scenarios (bad deploys, rollbacks, drift) |
| Ch 17: dbt slim CI | Ch 26: reliability and security as NFRs |
| Ch 18: cloud services and IAM that Terraform now manages | Ch 27: platform engineering, golden paths, self-service templates |

## Key references
| Resource | Why |
|---|---|
| [Dockerfile best practices](https://docs.docker.com/build/building/best-practices/) | Layers, multi-stage, security |
| [Docker Compose file reference](https://docs.docker.com/reference/compose-file/) | Every compose key |
| [Kubernetes concepts](https://kubernetes.io/docs/concepts/) | Workloads, config, security |
| [GitHub Actions documentation](https://docs.github.com/en/actions) | Workflows, environments, OIDC |
| [Azure Pipelines YAML schema](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/) | Azure DevOps equivalent |
| [Databricks Asset Bundles](https://docs.databricks.com/aws/en/dev-tools/bundles/) | Bundle configuration and CLI |
| [Terraform documentation](https://developer.hashicorp.com/terraform/docs) | Language, state, backends |
| [AWS provider S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3) | Remote state and `use_lockfile` |
| [The Twelve-Factor App](https://12factor.net/) | Config, build/release/run, disposability |
