# 12: Interview Questions

> 25 questions with model answers, then rapid-fire. Say the answer out loud, then compare.

## Docker
**1. What is the difference between a container and a virtual machine?**
A VM virtualizes hardware and runs its own kernel; a container is a process isolated with Linux namespaces and limited with cgroups, sharing the host kernel. Containers start in milliseconds and are megabytes, not gigabytes, but isolation is weaker, which is why you still run as non-root and keep images minimal.

**2. How do you make a Python job's image small and secure?**
Slim or distroless base, multi-stage build (build wheels, install into a clean runtime stage), non-root numeric user, `.dockerignore`, no secrets in layers (BuildKit secret mounts), pinned base and dependencies, regular rebuilds, a vulnerability scan in CI. FoodRun went from 1,664 MB as root to 196 MB as uid 10001.

**3. Why order Dockerfile instructions carefully?**
Each instruction is a cached layer; a change invalidates that layer and everything after it. Copy dependency files and install them before copying source code, so code changes rebuild in seconds. In CI use a remote cache because runners start empty.

**4. How do you pass configuration and secrets to a container?**
Config through environment variables (twelve-factor), files through volumes. Secrets through the orchestrator's secret mechanism or a secret manager read with the workload's identity, never baked into the image or committed `.env` files.

**5. When do you use Docker Compose, and when not?**
For local development stacks and CI integration tests: several services with healthchecks, a shared network, volumes. It's single-host with no self-healing or rolling deploys, so production uses Kubernetes, a managed container service or the data platform's own job runner.

## Kubernetes
**6. Explain pod, Deployment, Job and CronJob.**
A pod is one or more containers scheduled together. A Deployment keeps N replicas of a long-running pod with rolling updates. A Job runs pods to completion with retries. A CronJob creates Jobs on a schedule. Batch data work uses Jobs/CronJobs; services like an Airflow webserver use Deployments.

**7. What are requests and limits, and what happens if a pod exceeds them?**
Requests are what the scheduler reserves to place the pod; limits are the cap. Over the memory limit the container is OOMKilled (exit 137); over a CPU limit it's throttled. Size them from real runs, and watch for OOMKilled executors in Spark on Kubernetes.

**8. How does a pod access S3 or ADLS without keys?**
A Kubernetes ServiceAccount is bound to a cloud identity: IRSA or EKS Pod Identity on AWS, Workload Identity on AKS and GKE. The pod gets short-lived credentials automatically, so there's nothing to leak or rotate.

**9. How do Spark and Airflow run on Kubernetes?**
Spark: `spark-submit --master k8s://...` creates a driver pod that requests executor pods, or the Spark Operator's SparkApplication object. Airflow: the KubernetesExecutor runs each task in its own pod, and KubernetesPodOperator runs any container image as a task.

## CI/CD
**10. What does a good CI pipeline for a data project contain?**
Lint and format (ruff, sqlfluff), unit tests for transforms, integration tests against real services in containers, IaC validation and plan, bundle/dbt validation, policy and security scans, then build the artifact once. Required checks with branch protection, under about 10 minutes for a PR.

**11. Continuous delivery vs continuous deployment?**
Delivery: every merge produces a deployable release, and prod needs one approval. Deployment: every merge goes to prod automatically. Most data teams do delivery: dev and test automatic, prod gated.

**12. How do you authenticate CI to the cloud?**
OIDC federation: the CI system issues a short-lived signed token per run, the cloud exchanges it for temporary credentials of a role whose trust policy only accepts that repo, branch and environment. No stored keys. In Azure DevOps it's a service connection with workload identity federation.

**13. How do you test a data pipeline beyond unit tests?**
Integration tests with real databases or Kafka in containers, data tests on outputs (dbt tests, Great Expectations, Soda), contract tests between producers and consumers, smoke tests after deploy, and comparison runs (old vs new output) for risky changes.

**14. What are GitHub Actions environments for?**
Protection rules (required reviewers, wait timers, allowed branches) and per-environment secrets and variables. A deploy job that targets the `prod` environment pauses for approval and gets prod's role ARN, not dev's.

## Databricks Asset Bundles
**15. What problem do Asset Bundles solve?**
Jobs and pipelines clicked together in the UI can't be reviewed, versioned or reproduced across workspaces. A bundle defines them as YAML plus code in git, with targets per environment, and the CLI deploys them declaratively. Dev mode gives engineers isolated, paused copies; prod runs as a service principal.

**16. Bundles or Terraform for Databricks?**
Both, split by ownership: Terraform for workspaces, networking, Unity Catalog metastores, storage credentials, cluster policies and permissions (the platform); bundles for jobs, pipelines and their code (the data team's application). They change at different speeds and have different reviewers.

## Terraform
**17. What is Terraform state and why does it matter?**
A mapping from resource addresses in code to real object IDs and attributes. Plans compare code with state and reality. It must be remote (shared, versioned, encrypted), locked during applies, and protected because it can contain secrets. Never edit it by hand: use moved, import and `state` commands.

**18. How do you handle multiple environments?**
One reusable module per platform standard, called from a directory per environment with its own backend key (ideally its own account), with validated variables and only real differences varying. Workspaces are an alternative but make it easy to apply to the wrong environment.

**19. What is drift and how do you detect it?**
Real infrastructure diverging from code because of manual changes. A scheduled `terraform plan -detailed-exitcode` (exit 2 = changes) alerts on it; removing console write access in prod prevents it.

**20. How do you protect production resources from accidental deletion?**
`prevent_destroy` on stateful resources, `force_destroy = false` on buckets, deletion protection flags on databases, a pipeline role without delete permissions, approval on every prod plan, and backups/versioning. Destroy isn't transactional: a failed destroy can leave a partial environment, as lab 07 showed.

**21. What do you look for when reviewing a Terraform plan?**
Replacements (`-/+`) and destroys of stateful resources, changes to IAM and network exposure, unexpected changes in resources the PR didn't touch (drift or a provider upgrade), and whether the change count matches what the PR claims.

## Environments and release
**22. Why "build once, deploy many"?**
So prod runs exactly what was tested. Rebuilding per environment can pull different base images or dependency versions. Tag immutably (SHA or content hash), promote the same digest, and change only configuration per environment.

**23. How do you roll back a bad data pipeline release?**
Redeploy the previous artifact; revert and apply infrastructure. For data: idempotent reruns, Delta/Iceberg time travel and RESTORE, recompute from raw. Often roll forward with a fix through the same pipeline, especially after schema changes.

**24. How do you make a breaking schema change safely?**
Expand → migrate → contract: add the new column, write both, backfill, move consumers, then remove the old column in a later release. Communicate through a data contract with a deprecation date; check lineage and query logs before contracting.

**25. Walk me through how you'd set up DevOps for a new data team.**
Git with trunk-based development and branch protection; pre-commit; CI with lint, unit, integration, IaC and bundle validation; artifacts built once and pushed to a registry; Terraform modules and per-environment state in separate accounts; bundles or DAG deploys per environment; OIDC everywhere; dev auto-deploy, prod with approval; drift detection, smoke tests and alerts. Start small (lint, tests, one environment) and add gates as the team grows.

## Rapid-fire
| Question | Short answer |
|---|---|
| Exit code 137? | Killed by SIGKILL, usually OOMKilled |
| `CMD` vs `ENTRYPOINT`? | Entrypoint is the program; CMD is default args (or the command if no entrypoint) |
| Named volume vs bind mount? | Docker-managed storage vs a host folder |
| `depends_on` waits for what? | Container start only, unless `condition: service_healthy` |
| Where should Terraform state live? | Remote, versioned, encrypted bucket with locking |
| S3 backend locking since 1.10? | `use_lockfile = true` (no DynamoDB needed) |
| `plan -detailed-exitcode` 2 means? | Changes present |
| Replace symbol in a plan? | `-/+` |
| Kubernetes object for a nightly batch? | CronJob |
| Bundle dev mode does what? | Prefixes names, pauses schedules, per-user paths |
| Store cloud keys in CI secrets? | No, use OIDC |
| `:latest` in prod? | Never; pin a tag or digest |
| Pre-commit purpose? | Run lint/format/secret checks before each commit |
| Azure DevOps equivalent of GitHub environment approvals? | Environments with approvals and checks |

---

**Next:** [13: Practice Plan and Checklist](13-practice-plan-and-checklist.md)
