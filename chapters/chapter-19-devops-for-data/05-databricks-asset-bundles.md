# 05: Databricks Asset Bundles

> Clicking jobs together in a workspace UI doesn't scale: nobody can review it, and dev and prod drift apart. A Databricks Asset Bundle keeps jobs, pipelines and their code in git as YAML, and deploys them per target with one command. This lesson builds FoodRun's daily job as a bundle and renders it for dev and prod.

## What you'll learn
- What a bundle contains: `databricks.yml`, resources, artifacts, targets, variables
- Development vs production mode
- The CLI workflow: validate, deploy, run, destroy
- Deploying bundles from CI with a service principal

**Lab:** [project/labs/lab_05_databricks_asset_bundles.py](project/labs/lab_05_databricks_asset_bundles.py) · output [results/labs/lab_05_databricks_asset_bundles.txt](project/results/labs/lab_05_databricks_asset_bundles.txt) · files [project/bundle/](project/bundle/)

⚠️ NOT RUN against a workspace: deploying needs a Databricks account. [bundle_render.py](project/bundle_render.py) merges and renders the bundle for a target roughly like `databricks bundle validate -t <target>`, so you can see what each target would deploy. The real CLI validates much more (schemas, permissions, the workspace itself). Field names are from the Databricks docs as of 2026 ⚠️ VERIFY against the current [bundle reference](https://docs.databricks.com/aws/en/dev-tools/bundles/).

---

## 1. Layout
```
bundle/
  databricks.yml                 # bundle name, variables, artifacts, targets
  resources/foodrun_daily.job.yml   # the job (could also hold pipelines, dashboards, schemas, volumes)
  src/ingest_orders.py           # notebook source for the first task
```
Databricks also offers templates: `databricks bundle init default-python` creates this layout for you, with tests and a CI example.

## 2. `databricks.yml`
```yaml
bundle:
  name: foodrun_pipeline
include:
  - resources/*.yml
variables:
  catalog:      {description: Unity Catalog catalog to write to, default: foodrun_dev}
  warehouse_id: {description: SQL warehouse for the dbt / SQL tasks}      # no default: every target must set it
  alert_email:  {default: data-alerts@example.com}
artifacts:
  foodrun_etl_wheel: {type: whl, path: ../app}     # builds the same package the Docker image contains
targets:
  dev:
    mode: development                 # prefixes names with [dev <user>], pauses schedules, per-user paths
    default: true
    workspace: {host: https://adb-1111111111111111.11.azuredatabricks.net}
    variables: {warehouse_id: dev-warehouse-id}
  prod:
    mode: production
    workspace:
      host: https://adb-2222222222222222.22.azuredatabricks.net
      root_path: /Workspace/Shared/.bundle/${bundle.name}/${bundle.target}
    run_as:
      service_principal_name: 00000000-0000-0000-0000-000000000000
    variables: {catalog: foodrun, warehouse_id: prod-warehouse-id}
    resources:
      jobs:
        foodrun_daily:
          job_clusters:
            - job_cluster_key: etl
              new_cluster: {num_workers: 8}        # prod overrides only the cluster size
```
And the job, in [resources/foodrun_daily.job.yml](project/bundle/resources/foodrun_daily.job.yml): a job cluster on Spot with fallback, three tasks `ingest → city_revenue → dbt_marts`, `max_concurrent_runs: 1`, failure emails, and a Quartz schedule at 02:30 IST. The tasks show the three common task types:
- `notebook_task`: Auto Loader ingest into bronze (Ch 7 and Ch 14 patterns).
- `python_wheel_task`: the same `foodrun-etl` package from lesson 01, built as a wheel by the `artifacts` section.
- `dbt_task`: `dbt build --target ${bundle.target}` on a SQL warehouse (Ch 17).

## 3. What each target deploys
Lab output:
```
target dev (mode: development)
    runs as        {'user': 'bharath@example.com'}
    job name       [dev bharath] foodrun-daily-dev
    schedule       0 30 2 * * ? PAUSED
    cluster        Standard_D4ds_v5 x 2 workers, SPOT_WITH_FALLBACK_AZURE
    catalog param  foodrun_dev
target prod (mode: production)
    runs as        {'service_principal_name': '00000000-0000-0000-0000-000000000000'}
    job name       foodrun-daily-prod
    schedule       0 30 2 * * ? UNPAUSED
    cluster        Standard_D4ds_v5 x 8 workers, SPOT_WITH_FALLBACK_AZURE
    catalog param  foodrun
```
- **Development mode** gives every engineer a personal copy: names prefixed with `[dev <user>]`, schedules paused (so ten copies don't all run at 02:30), files under the user's folder. You can deploy and run your branch without touching anyone else.
- **Production mode** checks that the deployment is set up safely (for example, it warns if `run_as` isn't set or the bundle is deployed from a dirty git state ⚠️ VERIFY exact checks). Jobs **run as a service principal**, so they don't break when an engineer leaves.
- **Target overrides** merge into the base resources. Lists of `job_clusters` and `tasks` merge by their key, so prod changes `num_workers` without repeating the whole cluster.
- **Variables** keep environment differences explicit. A required variable with no value fails validation:
  ```
  error: no value for variables ['warehouse_id'] in target dev
  ```

## 4. CLI workflow ⚠️ NOT RUN
```bash
databricks auth login --host https://adb-1111111111111111.11.azuredatabricks.net   # OAuth in the browser, once
databricks bundle validate -t dev        # syntax, schema, variables, permissions
databricks bundle deploy -t dev          # build artifacts, upload files, create/update the job
databricks bundle run -t dev foodrun_daily
databricks bundle summary -t dev         # what's deployed and its URLs
databricks bundle destroy -t dev         # remove everything this target deployed
```
`deploy` is declarative and keeps its own state in the workspace (under the bundle's root path): resources removed from the YAML are removed from the workspace on the next deploy. Under the hood, bundles have used Terraform; newer CLI versions are moving to a direct deployment engine ⚠️ VERIFY current status.

## 5. Bundles in CI/CD
```yaml
# a job in .github/workflows/deploy.yml (⚠️ NOT RUN)
- uses: databricks/setup-cli@main
- run: databricks bundle validate -t prod
- run: databricks bundle deploy -t prod
  env:
    DATABRICKS_HOST: ${{ vars.DATABRICKS_HOST }}
    DATABRICKS_CLIENT_ID: ${{ vars.DATABRICKS_SP_CLIENT_ID }}
    DATABRICKS_AUTH_TYPE: github-oidc        # workload identity federation: no client secret stored ⚠️ VERIFY
```
- Validate on every PR, deploy to dev/test on merge, deploy to prod after an environment approval (lesson 04).
- Authenticate as a **service principal**, ideally with OIDC federation from GitHub Actions or Azure DevOps, instead of a personal access token.
- Keep workspace-level infrastructure (the workspace, Unity Catalog metastore, storage credentials, cluster policies) in **Terraform** (lessons 06–07) and jobs/pipelines in **bundles**. The platform team owns the first, data teams own the second.

## 6. Alternatives you'll hear about
| Tool | When |
|---|---|
| Databricks Terraform provider (`databricks_job`) | Platform resources; jobs too if a team already does everything in Terraform |
| dbx | Older Databricks Labs tool, replaced by bundles |
| REST API / SDK scripts | Custom tooling; you rebuild what bundles already give you |
| Repos/Git folders + UI jobs | Fine for exploration, not for production |

On AWS the same idea appears as Glue jobs in Terraform/CDK, on Azure as ADF pipelines deployed through ARM templates or the ADF Git integration (Ch 18), and in Airflow as DAG files deployed by CI (Ch 16).

## 7. Interview answer
> "We define Databricks jobs as Asset Bundles in git: the job, its cluster, its tasks and the wheel it runs are YAML plus code, with one target per environment. Dev targets use development mode, so each engineer gets a prefixed, paused copy. Prod runs as a service principal with overrides only for what differs, like cluster size and catalog. CI validates the bundle on every PR and deploys it per environment after approval, authenticated with OIDC rather than tokens. Workspace infrastructure stays in Terraform; jobs live in bundles next to the code."

---

**Next:** [06: Terraform Basics: Providers, Resources, State](06-terraform-basics.md)
