# 08: Environment Strategy: dev → test → prod

> Everything in this chapter comes together here: how many environments a data platform needs, what differs between them, how code and data move through them, and how to keep prod safe without slowing everyone down.

## What you'll learn
- What each environment is for, and what data it holds
- Build once, promote the same artifact
- Configuration per environment, and where secrets live
- Branching and release flow; approvals; rollback
- Data-specific problems: test data, schema changes, backfills

No lab of its own: the mini project (lesson 09) runs this flow end to end.

---

## 1. Three environments, three jobs
| | dev | test (staging, QA, UAT) | prod |
|---|---|---|---|
| Purpose | Build and try things; break freely | Prove a release works like prod, with prod-like data volume | Serve the business |
| Who deploys | Engineers (personal targets, lesson 05) and CI on merge | CI automatically after dev succeeds | CI after an approval |
| Data | Small synthetic or sampled, masked | Masked copy or subset of prod, refreshed regularly; or read-only access to prod data | Real |
| Size | Tiny clusters, auto-terminate, Spot | Close to prod for the runs that matter | Sized for SLAs |
| Access | Broad for the team | Limited | Humans read-only; changes via pipeline; break-glass for incidents |
| Teardown | `force_destroy`, short retention (dev: 7 days in lesson 07) | Rebuildable | `prevent_destroy`, long retention (prod: 90 days) |
| Account / subscription | Separate | Separate | Separate |

Small teams often run only dev and prod, and use **ephemeral environments** per pull request (a schema `pr_123`, a bundle dev target, a Terraform workspace) instead of a long-lived test. That's fine if the PR checks are strong and prod has an approval.

## 2. Build once, promote the artifact
The single most important rule: **the thing you tested is the thing you deploy.**
- CI builds the image once, tagged with the git SHA or version + content hash (`foodrun-etl:1.0.0-5133327e5a` in the mini project), and pushes it to a registry.
- dev, test and prod deploy **that same digest**. Never rebuild for prod: a rebuild can pull a newer base image or library and ship something nobody tested.
- The same applies to wheels, bundles (deploy the same git commit to each target) and dbt projects.
- Tags are immutable by convention; enable immutable tags in the registry (ECR, ACR, Artifact Registry support it) so nobody overwrites `1.0.0`.

## 3. What differs per environment: configuration, never code
| Differs | How it's injected |
|---|---|
| Endpoints, catalog/database names, bucket names | Environment variables, Terraform variables per env directory, bundle target variables, dbt targets |
| Sizes (workers, memory, partitions) | Same mechanisms; prod overrides only the size (lesson 05) |
| Schedules (paused in dev) | Bundle development mode, Airflow `is_paused_upon_creation`, CronJob `suspend: true` |
| Credentials | A secret manager per environment (AWS Secrets Manager, Azure Key Vault, GCP Secret Manager), read by the workload's identity at runtime |
| Alert routing | Dev to a team channel, prod to on-call paging |

Anti-patterns: `if env == "prod":` branches scattered through code, different code on different branches (a `prod` branch that drifts from `main`), and one shared credential for every environment.

**Secrets:** never in git, images, Terraform variables files or CI logs. Workloads use identities (IAM roles, managed identities, Kubernetes service accounts bound to cloud roles) to fetch secrets or, better, to access resources directly with no secret at all. CI uses OIDC (lesson 04). Rotate what remains.

## 4. Branching and release flow
**Trunk-based** (recommended for most data teams): short-lived feature branches → pull request with required checks → merge to `main` → CI builds once → auto-deploy dev → test → approval → prod. Releases are small and frequent, so each is low risk.

**GitFlow / environment branches** (`develop`, `release/*`, `prod`) still appear in enterprises. They work, but merges between long-lived branches cause drift and "it was fixed in develop but not in prod". If you inherit it, at least make sure the same artifact moves forward rather than being rebuilt per branch.

Version things people depend on: the ETL package (semantic versioning, `1.0.0`), data contracts and schemas (Ch 20), shared Terraform modules (`?ref=v1.4.0`).

## 5. Promotion gates
What must be true before something reaches the next environment:
1. **PR → main:** lint, unit, integration, `terraform validate` + plan, `bundle validate`, policy checks, security scans, review.
2. **dev → test:** deployed cleanly, smoke test passed, data tests on the dev run passed.
3. **test → prod:** test-environment run on realistic data passed, plan reviewed (no unexpected replacements or destroys), **human approval** (GitHub environment reviewers, Azure DevOps approvals and checks), change window if the business has one.

Solutions exercise 20 checks a simple version of the rule "promote a digest only if the same digest passed in the environment below".

## 6. Rollback and roll forward
- **Code:** redeploy the previous image tag / bundle commit. That's quick because artifacts are immutable and kept.
- **Infrastructure:** revert the commit and apply. Some changes can't be undone that way (a deleted bucket, a dropped column), so review destructive plans and keep backups.
- **Data:** the hard part. Use Delta/Iceberg time travel and `RESTORE` (Ch 7), write to new partitions and swap atomically, keep raw data so you can recompute (Ch 16 backfills), and make loads idempotent so a rerun after a fix is safe.
- Often **roll forward** (a quick fix through the same pipeline) is safer than rolling back a schema change that new data already depends on.
- Deployment strategies from services also apply to data: **blue-green** (build the new table/version beside the old one, switch a view), **canary** (run the new job on one city or 5% of partitions and compare), **shadow** (run new and old in parallel and diff outputs before switching consumers).

## 7. Data-specific problems
- **Test data:** synthetic generators for dev, masked prod subsets for test (mask PII before it leaves prod, Ch 20). Never copy raw prod PII into dev.
- **Schema changes** need expand → migrate → contract: add the new column (nullable), deploy producers and consumers that handle both, backfill, then drop the old column in a later release. A rename in one step breaks consumers.
- **Stateful streaming jobs** (Ch 14) carry checkpoints. Some code changes are incompatible with existing checkpoints; plan a new checkpoint plus a replay, or use the engine's upgrade rules.
- **Backfills** run in prod with prod data; treat them as releases (a ticket, a plan, a dry run on one partition, monitoring).
- **Environment parity costs money.** Keep test close to prod in *shape* (same services, same config, partitioning and file sizes) rather than full size, and run the big tests on a schedule.

## 8. Interview answer
> "We have dev, test and prod in separate accounts. Everything goes through trunk-based development: PRs with required checks, merge to main, build the artifact once with an immutable tag, deploy it automatically to dev and test, and promote the same digest to prod after a smoke test, data tests and a human approval on the plan. Environments differ only in configuration from variables and targets, secrets come from each environment's secret manager through workload identities, and prod is read-only for humans. Rollback means redeploying the previous artifact, and for data we rely on idempotent loads, time travel and expand-migrate-contract schema changes."

---

**Next:** [09: Mini Project: FoodRun Release Pipeline](09-mini-project-release-pipeline.md)
