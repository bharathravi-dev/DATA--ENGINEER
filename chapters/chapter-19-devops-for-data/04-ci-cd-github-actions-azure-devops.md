# 04: CI/CD with GitHub Actions and Azure DevOps

> CI checks every change automatically before it merges; CD ships the merged change to environments the same way every time. This lesson builds FoodRun's pipeline (lint → unit tests → integration tests → image → deploy), runs its first jobs locally, and shows a pull request being blocked by a failing check.

## What you'll learn
- CI vs continuous delivery vs continuous deployment
- GitHub Actions: workflows, jobs, steps, `needs`, service containers, permissions, environments, OIDC
- The same pipeline in Azure DevOps
- Branch protection, pre-commit, and what to test in a data pipeline

**Lab:** [project/labs/lab_04_ci_github_actions.py](project/labs/lab_04_ci_github_actions.py) · output [results/labs/lab_04_ci_github_actions.txt](project/results/labs/lab_04_ci_github_actions.txt) · files [project/ci/](project/ci/)

The workflows haven't run on GitHub itself (this course never pushes). [ci_runner.py](project/ci_runner.py) runs the `run:` steps of a workflow locally, starts its service containers with Docker and skips the `uses:` actions. To see the real thing, copy `ci/github-workflows/*.yml` into `.github/workflows/` of a test repository of your own. [`act`](https://github.com/nektos/act) is another way to run workflows locally ⚠️ NOT RUN.

---

## 1. Words
- **Continuous integration (CI):** every push and pull request is built and tested automatically, so `main` always works.
- **Continuous delivery:** every merged change produces a release that *could* go to production with one approval.
- **Continuous deployment:** it goes to production automatically, with no human step. Most data teams do continuous delivery: dev deploys automatically, prod has an approval.
- **Artifact:** what CI builds once and every environment then deploys: a container image, a wheel, a bundle. Never rebuild for prod (lesson 08).

## 2. FoodRun's CI workflow
[ci/github-workflows/ci.yml](project/ci/github-workflows/ci.yml) (in a real repo: `.github/workflows/ci.yml`):
```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read            # least privilege for the GITHUB_TOKEN
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true  # a new push cancels the old run of the same branch

jobs:
  lint-test:
    runs-on: ubuntu-latest
    defaults: {run: {working-directory: app}}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12", cache: pip}
      - name: Install
        run: pip install -e ".[dev]"
      - name: Lint
        run: ruff check . && ruff format --check .
      - name: Unit tests
        run: python -m pytest -q -m "not integration"

  integration:
    needs: lint-test
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:17-alpine
        env: {POSTGRES_DB: foodrun, POSTGRES_USER: foodrun, POSTGRES_PASSWORD: ci-only}
        ports: ["5432:5432"]
        options: --health-cmd "pg_isready -U foodrun" --health-interval 2s --health-retries 30
    env:
      FOODRUN_DSN: postgresql://foodrun:ci-only@localhost:5432/foodrun
    steps: [checkout, setup-python, install, "pytest -m integration"]

  build-image:
    needs: integration
    permissions: {contents: read, packages: write}
    steps: [checkout, buildx, "login to ghcr.io (main only)", "build-push (push only on main), tag = git SHA, gha cache"]

  terraform-check:          # no needs: runs in parallel
    steps: ["terraform fmt -check -recursive", "init -backend=false + validate for dev and prod"]
```
The pieces:
- **Triggers (`on`)**: pull requests and pushes to main. Others: `schedule` (cron), `workflow_dispatch` (a manual button), `workflow_run` (after another workflow), `paths:` filters (only run when `app/**` changed).
- **Jobs run in parallel** on fresh VMs unless `needs:` orders them. Steps in a job run in order and share the filesystem.
- **`uses:`** runs a reusable action (checkout, setup-python, docker build-push). Pin third-party actions to a full commit SHA in security-sensitive repos; a tag can be moved.
- **Service containers** give a job a real Postgres, the CI equivalent of lesson 02's compose stack.
- **`permissions:`** limits what the automatic `GITHUB_TOKEN` can do. Default to `contents: read` and add per job (`packages: write` to push an image).
- **Secrets** (`${{ secrets.X }}`) are masked in logs and not given to workflows triggered from forks. **Variables** (`${{ vars.X }}`) are for non-secret config. Both can be set per **environment**.

The lab printed the job graph and then ran the first two jobs:
```
graph: lint-test -> integration -> build-image ; terraform-check runs in parallel
=== job lint-test ===
  [4] Lint: ok        All checks passed!  7 files already formatted
  [5] Unit tests: ok  4 passed, 1 deselected
=== job integration (needs: lint-test) ===
    service postgres: postgres:17-alpine (healthy)
  [4] Integration tests: ok  1 passed, 4 deselected
```

## 3. A pull request that fails
The lab added an unused import and a badly formatted line, the way a rushed PR does:
```
  [4] Lint: FAILED (1)
        Found 2 errors.
        [*] 2 fixable with `--fix`.
=== job lint-test: failure ===
stopping: later jobs need this one
```
With **branch protection** on `main` (Settings → Branches/Rulesets: require pull requests, require the `lint-test` and `integration` checks, require review, block force pushes), this PR can't merge until it's fixed. That's the whole point: humans review logic, machines enforce the rules.

Catch it even earlier with **pre-commit** ([.pre-commit-config.yaml](project/.pre-commit-config.yaml)): `pip install pre-commit && pre-commit install` and ruff, YAML checks, private-key detection and `terraform fmt` run on every `git commit`.

## 4. CD: deploying with OIDC and environments
[ci/github-workflows/deploy.yml](project/ci/github-workflows/deploy.yml) ⚠️ NOT RUN:
```yaml
on:
  workflow_run: {workflows: [ci], types: [completed], branches: [main]}
permissions:
  contents: read
  id-token: write            # allows requesting the OIDC token for AWS
jobs:
  deploy:
    strategy:
      max-parallel: 1
      matrix: {env: [dev, prod]}
    environment: ${{ matrix.env }}          # prod has "required reviewers" configured
    concurrency: deploy-${{ matrix.env }}
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.AWS_DEPLOY_ROLE_ARN }}
          aws-region: ap-south-1
      - run: terraform init && terraform plan -out=tfplan && terraform apply tfplan
      - run: ./scripts/smoke_test.sh ${{ matrix.env }}
```
- **OIDC federation**: GitHub issues a short-lived signed token saying "repo X, branch main, environment prod". AWS (an IAM role with a trust policy on `token.actions.githubusercontent.com`), Azure (a federated credential on an app registration) or GCP (workload identity federation) exchange it for temporary credentials. **No long-lived cloud keys in GitHub secrets**, which is the single most important CD security practice. Restrict the trust policy's `sub` claim to the repo and environment.
- **Environments** carry protection rules (required reviewers, wait timers, allowed branches) and their own secrets and variables. That's where the prod approval lives.
- **`concurrency` per environment** stops two deploys from racing on the same Terraform state.
- **Smoke test** after deploy: a quick check that the thing works (the mini project's checks bucket versioning, a test write and the Glue database).

## 5. The same pipeline in Azure DevOps
Many enterprises (especially Azure and Databricks shops) use Azure DevOps Pipelines. [ci/azure-devops/azure-pipelines.yml](project/ci/azure-devops/azure-pipelines.yml) ⚠️ NOT RUN is a translation:
| GitHub Actions | Azure DevOps |
|---|---|
| workflow file in `.github/workflows/` | `azure-pipelines.yml` (any path, registered as a pipeline) |
| `on: push / pull_request` | `trigger:` / `pr:` (for Azure Repos, PR builds come from branch policies) |
| jobs with `needs:` | `stages:` → `jobs:` with `dependsOn:` |
| `uses: actions/setup-python` | `task: UsePythonVersion@0` |
| `services:` | `resources: containers:` + `services:` on the job |
| environment with required reviewers | `deployment:` job targeting an **Environment** with *Approvals and checks* |
| secrets / vars | variable groups (linked to Key Vault), pipeline variables |
| OIDC to cloud | service connections with **workload identity federation** |
| branch protection | branch policies (build validation, reviewers) |

The concepts are identical; only the YAML differs. Learn one well and map the other.

## 6. What to test in a data pipeline
| Layer | Example | Where it runs |
|---|---|---|
| Lint + format + type check | ruff, mypy, sqlfluff for SQL, `terraform fmt/validate`, `databricks bundle validate` | Every PR, seconds |
| Unit tests | `parse_orders` rejects a negative amount; a PySpark transform with a tiny DataFrame (Ch 9) | Every PR |
| Integration tests | The upsert against real Postgres; reading Kafka in a container | Every PR (service containers) |
| Data tests | dbt tests, Great Expectations / Soda checks on output (Ch 17, Ch 20) | After a run in dev/test, and in prod |
| Contract tests | The producer's schema still matches the consumer's expectation (Ch 20) | PR on either side |
| Smoke test | Deployed job runs on a small input; bucket exists and is writable | After every deploy |

Keep the PR pipeline under about 10 minutes; move slow end-to-end runs to merges or a nightly schedule. dbt's slim CI (`state:modified+ --defer`, Ch 17 lab 09) is the data version of "only test what changed".

## 7. Interview answer
> "On every pull request CI runs lint, unit tests and integration tests against service containers, and validates the Terraform and the Databricks bundle; branch protection makes those checks required. On merge it builds the image once, tags it with the commit SHA and pushes it. CD deploys that same artifact to dev automatically and to prod after an environment approval, using OIDC federation so there are no stored cloud keys, with a concurrency lock per environment and a smoke test after each deploy. The same structure maps directly to Azure DevOps stages, environments and service connections."

---

**Next:** [05: Databricks Asset Bundles](05-databricks-asset-bundles.md)
