# Chapter 19 project: DevOps for the FoodRun ETL

Labs and the mini project for [Chapter 19](../README.md).

```
project/
  app/                      the foodrun-etl Python package: src/, tests/, pyproject.toml, Dockerfile, .dockerignore
  labs/lab_01..07_*.py      labs numbered by lesson; labs/docker/Dockerfile.naive for lab 01
  compose/docker-compose.yml   Postgres + ETL job + test runner (lab 02, mini project)
  k8s/                      foodrun-etl.yaml (Namespace, ConfigMap, Secret, CronJob), bad-job.yaml
  k8s_policy.py             policy checks for manifests (pinned image, limits, non-root, secrets, concurrency)
  ci/github-workflows/      ci.yml (lint, unit, integration, image, terraform) and deploy.yml (OIDC, environments)
  ci/azure-devops/          azure-pipelines.yml, the same pipeline in Azure DevOps (not run)
  ci_runner.py              runs a workflow's run-steps locally, with service containers
  .pre-commit-config.yaml   ruff, YAML, private-key and terraform fmt hooks
  bundle/                   Databricks Asset Bundle: databricks.yml, resources/, src/
  bundle_render.py          renders a bundle target (merge, variables, dev mode)
  terraform/                bootstrap/ (state bucket), modules/data_lake/, envs/dev, envs/prod, local.s3.tfbackend
  common.py                 shell helper, Docker build args, Terraform + moto helpers
  release.py                the mini project: the release pipeline
  tests/                    5 pytest tests for the tooling (no Docker needed)
  solutions/solutions.py    checks for exercises 6, 11, 14, 20
  results/                  outputs from 2026-12-15
  work/                     generated data, logs, emulator state (git-ignored)
```
Tested with Docker 29.9 (Compose v5.7), Terraform 1.17.3 with AWS provider 6.75, moto 5.2.7, kubectl 1.37, ruff, pytest, Python 3.12 in the image and 3.13 on the host.

Notes:
- The AWS credentials in `common.py` and `local.s3.tfbackend` (`testing`) are moto's fake values. Never put real keys in code or tfvars.
- `work/pg_password.txt` is created by the labs with a local-only password and is git-ignored.
- Behind a TLS-intercepting corporate proxy, set `FOODRUN_BUILD_CA=/path/to/ca.pem` and the builds pass it to pip as a BuildKit secret.
- Terraform state for the labs lives in the emulator's `foodrun-tfstate` bucket; `release.py --fresh` resets it.
