# 09: Mini Project: FoodRun Release Pipeline

> Build a release pipeline that takes the FoodRun ETL from a code change to production: lint and test, build an immutable image, integration-test it with Compose, pass security gates, deploy infrastructure to dev with a smoke test, stop for an approval, promote to prod, and prove a rerun changes nothing.

**Code:** [project/release.py](project/release.py) · outputs [results/release_gate.txt](project/results/release_gate.txt) (stops at approval) and [results/release_approved.txt](project/results/release_approved.txt) (approved)

---

## 1. The brief
FoodRun's ETL used to be deployed by copying a script to a VM and running Terraform from a laptop. Last quarter that caused a prod outage (an untested dependency upgrade) and a 2-day mystery (someone changed a bucket in the console). The new rules:
1. Nothing reaches prod without passing automated checks.
2. Prod runs exactly what was tested: one immutable artifact.
3. Infrastructure changes come from code, with a reviewed plan.
4. Prod needs a human approval.
5. Running the pipeline again with no changes must change nothing.

## 2. Stages
`release.py` runs the same stages a GitHub Actions or Azure DevOps pipeline would (lesson 04), locally, against Docker and the moto emulator:
| # | Stage | What it does | Fails when |
|---|---|---|---|
| 1 | lint + unit tests | `ruff check`, `ruff format --check`, `pytest -m "not integration"` | Style errors, a broken transform |
| 2 | build image | `docker build`, tag = `version-<hash of src, pyproject.toml, Dockerfile>` | Build error |
| 3 | integration test | Compose: Postgres + the test runner (5 tests), then the new image as a job; checks the warehouse rows for 2026-03-01 | SQL or upsert broken, wrong numbers |
| 4 | security gates | Image user is not root; secret scan of the project (AWS keys, private keys, `password = "..."`); Kubernetes policy on the manifest; bundle renders for dev and prod | Any finding |
| 5 | deploy dev | `terraform validate` (dev, prod), `plan -detailed-exitcode`, apply the saved plan, smoke test (versioning on, test write, Glue db exists) | Invalid config, apply error, smoke test |
| 6 | promote to prod | `plan` for prod; apply **only if** `APPROVE_PROD=yes` | Plan error (no approval = waits, not fails) |
| 7 | rerun | Recompute the tag (must be identical), plan dev and prod again (exit codes must be 0) | Non-reproducible build, non-converging infrastructure |

## 3. Run it
```bash
cd project
./run_local.sh            # tests, solutions, then: release.py --fresh (stops at approval), then APPROVE_PROD=yes
# or step by step:
python release.py --fresh             # reset the emulator, run to the approval gate
APPROVE_PROD=yes python release.py    # approve: prod gets applied
```
Needs Docker running and Terraform on your PATH (or `TERRAFORM=/path/to/terraform`). The first run downloads the Postgres and Python images and the AWS provider.

## 4. Results (2026-12-15)
First run, without approval:
```
6. promote to prod
  Plan: 8 to add, 0 to change, 0 to destroy.
  waiting for approval: re-run with APPROVE_PROD=yes (in GitHub: a required reviewer on the prod environment)
7. rerun: nothing changes
  image tag again: 1.0.0-5133327e5a (same: True); terraform plan exit codes dev/prod: [0, 2] (0 = no changes)
summary
  1. lint + unit tests             passed     0.2s
  2. build image                   passed     1.1s  1.0.0-5133327e5a
  3. integration test (compose)    passed     8.4s
  4. security gates                passed     0.3s
  5. deploy dev + smoke test       passed    19.4s
  6. promote to prod               passed     6.6s  WAITING FOR APPROVAL
  7. rerun: nothing changes        passed    14.2s
```
Prod's plan exit code is still 2 (changes pending) because nobody approved it: the gate held.

Approved run:
```
3. integration test (compose)
  5 passed in 0.23s
  warehouse after job: ['Delhi=70.00', 'Pune=150.00']
4. security gates
  image user id: 10001 (must not be 0)
  secret scan: 0 findings []
  ok   k8s/foodrun-etl.yaml CronJob/foodrun-etl-nightly
  bundle renders for: ['dev', 'prod']
5. deploy dev + smoke test
  smoke test: bucket versioning Enabled, write ok, glue db ['foodrun_curated_dev']
6. promote to prod
  Apply complete! Resources: 8 added, 0 changed, 0 destroyed.
7. rerun: nothing changes
  image tag again: 1.0.0-5133327e5a (same: True); terraform plan exit codes dev/prod: [0, 0] (0 = no changes)
```
Every rule from the brief has evidence: checks passed before deploy (1), one content-addressed tag used throughout (2), plans before applies (3), an approval gate that held (4), and a rerun with identical tag and zero infrastructure changes (5).

## 5. Design notes
- **Content-hash tags.** The tag changes only when the source, dependencies declaration or Dockerfile changes, so a rerun produces the same tag and the same image. With a git repository you'd use the commit SHA; the idea is the same.
- **The integration check filters on `order_date = 2026-03-01`**: the integration tests leave their own rows in the same table, and an assertion on the whole table would be flaky. Test data isolation is a real-world problem too (unique schemas or prefixes per test run).
- **The smoke test is tiny on purpose**: it proves the deployment is usable (bucket writable, versioning on, catalog present) in seconds, not that every feature works.
- **Locally the gate is an environment variable; in CI it's an environment protection rule.** The pipeline structure is what transfers.
- **What's simulated:** the registry push (images stay local), the cloud (moto), the approval (env var), and the Kubernetes/Databricks deploys (checked, not applied). See lessons 03 and 05 for what the real deploys look like.

## 6. Make it yours
1. Add a stage that runs `trivy image foodrun-etl:<tag>` and fails on HIGH/CRITICAL findings (install Trivy on your Mac first).
2. Break something on purpose and watch the right stage stop the pipeline: a negative amount accepted by `parse_orders`, `USER root` in the Dockerfile, `password = "hunter22"` in a Python file, `force_destroy = true` in prod.
3. Add a `test` environment (`terraform/envs/test`, a bundle target, a stage between dev and prod).
4. Port `release.py`'s stages to a real GitHub Actions workflow in a throwaway repository of your own, with an AWS free-tier account and OIDC (delete the resources afterwards and set a budget alert).
5. Add `lifecycle { prevent_destroy = true }` to the lake bucket and show that `terraform destroy` on prod now fails at plan time, before anything is deleted (compare with lesson 07's partial destroy).

## 7. How to talk about it
> "I built a release pipeline for an ETL job: lint and unit tests, an image tagged by content hash, integration tests with Postgres in Compose, security gates for root users, secrets and Kubernetes policy, Terraform deploys to dev with a smoke test, and an approval gate before prod. A second run produced the same tag and Terraform plans with no changes, which proved the build is reproducible and the infrastructure converges. Locally the cloud is an emulator and the approval is a flag; in CI they become a real account with OIDC and an environment protection rule."

---

**Next:** [10: Exercises](10-exercises.md)
