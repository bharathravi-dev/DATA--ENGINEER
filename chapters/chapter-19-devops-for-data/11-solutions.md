# 11: Solutions

> Try each exercise first. Checked by script: 6, 11, 14, 20 (`cd project && python solutions/solutions.py`, output in [results/solutions.txt](project/results/solutions.txt)).

## A. Docker and Compose
**1.** An image is an immutable stack of layers plus metadata; a container is a running instance with a writable layer. A tag (`1.0.0`, `latest`) is a movable name; a digest (`sha256:...`) is the content hash and never changes. `:latest` can point to a different image tomorrow, so two nodes can run different code, rollbacks are unclear and a rebuild can ship untested changes. Pin a version tag, ideally a digest.

**2.**
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt     # cached until requirements change
COPY . .
RUN useradd --uid 10001 app
USER app
CMD ["python", "main.py"]
```
Other problems: the password is baked into the image metadata (anyone who can pull it can read it, `docker inspect` shows it), it runs as root, uses the full base image, has no `.dockerignore`, and uses shell-form `CMD` (signals like SIGTERM don't reach Python, so Kubernetes can't stop it gracefully).

**3.** `ARG` values are recorded in the image history (`docker history`) and the build cache, so the token leaks to anyone with the image. Use a BuildKit secret: `RUN --mount=type=secret,id=pip_token PIP_INDEX_URL=https://__token__:$(cat /run/secrets/pip_token)@...` and `docker build --secret id=pip_token,env=PIP_TOKEN`. Lesson 01's Dockerfile does exactly this for the CA certificate.

**4.** `depends_on` without a condition only waits until the Postgres *container started*; Postgres needs a few seconds before it accepts connections. Add a healthcheck (`pg_isready`) and `depends_on: postgres: condition: service_healthy` (or `docker compose up --wait`). The app should also retry connections briefly, because databases restart in production too.

**5.** Compose puts services on a private network where each service name is a DNS name and the container's own port is used (`postgres:5432`). `ports: "127.0.0.1:55432:5432"` publishes container port 5432 on your laptop's port 55432, only on the loopback interface.

**6.** Rejected: order 2 (non-positive amount), the second order 3 (duplicate order_id; the first one is kept, and `DELIVERED` is normalized to lower case), order 4 (`abc` is not a number), order 5 (unknown status `lost`). Order 6 is valid but cancelled, so it doesn't count toward revenue. 4 of 7 rejected = 0.57 > 0.05, so the CLI exits with code 2. Revenue of the valid rows: Pune 100.00, Delhi 70.00.
```
ex06 rejected: [('2', 'non-positive amount'), ('3', 'duplicate order_id'), ('4', 'parse error: InvalidOperation'), ('5', 'unknown status lost')]
ex06 reject ratio 0.57 -> exit 2 (job fails)
```

**7.** ⚠️ NOT RUN (image names and variables per the apache/kafka image docs; ⚠️ VERIFY):
```yaml
services:
  kafka:
    image: apache/kafka:4.1.1
    ports: ["127.0.0.1:9094:9094"]
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
      KAFKA_LISTENERS: INTERNAL://:9092,CONTROLLER://:9093,EXTERNAL://:9094
      KAFKA_ADVERTISED_LISTENERS: INTERNAL://kafka:9092,EXTERNAL://localhost:9094
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT,EXTERNAL:PLAINTEXT
      KAFKA_INTER_BROKER_LISTENER_NAME: INTERNAL
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
    healthcheck:
      test: ["CMD-SHELL", "/opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list"]
      interval: 5s
      retries: 20
  ui:
    image: provectuslabs/kafka-ui
    ports: ["127.0.0.1:8080:8080"]
    environment: {KAFKA_CLUSTERS_0_NAME: local, KAFKA_CLUSTERS_0_BOOTSTRAPSERVERS: kafka:9092}
    depends_on: {kafka: {condition: service_healthy}}
```
`KAFKA_ADVERTISED_LISTENERS` is the key: clients connect to the bootstrap address, then reconnect to whatever the broker *advertises*. Two listeners advertise two names, one for the compose network and one for your laptop (Ch 13 lesson on listeners).

## B. Kubernetes
**8.** The container exceeded its memory **limit** and the kernel killed it (137 = 128 + SIGKILL). Raise the memory limit (and `spark.executor.memoryOverhead`, which is part of the pod's memory), or reduce memory use: more partitions, less skew, avoid collecting large data, smaller broadcast (Ch 11).

**9.** `concurrencyPolicy: Forbid` (skip a new run while one is active) and a sensible `startingDeadlineSeconds`; also `activeDeadlineSeconds` so a hung run doesn't block forever. Duplicates become harmless if the load is **idempotent**, like FoodRun's upsert on `(order_date, city)` or a partition overwrite.

**10.** Base64 is an encoding, not encryption: anyone with repo access can decode it, and git history keeps it forever. Use External Secrets Operator or the Secrets Store CSI driver to sync from AWS Secrets Manager / Azure Key Vault / GCP Secret Manager, Sealed Secrets or SOPS for encrypted-in-git, and workload identity so many workloads need no secret at all. Also enable encryption at rest for etcd and RBAC on Secrets.

**11.** See `ex11_job_guardrails` in [solutions.py](project/solutions/solutions.py): it reuses `k8s_policy.check` and adds the two fields for `Job` (spec) and `CronJob` (`spec.jobTemplate.spec`).
```
ex11 good CronJob: ok
ex11 bad Job: [... 4 existing problems ..., 'Job has no backoffLimit', 'Job has no activeDeadlineSeconds']
```

## C. CI/CD
**12.** `lint-test → integration → build-image`, with `terraform-check` in parallel (it doesn't depend on the Python code). `build-image` is last so you never build and push an image from code that failed tests, and so the push (which needs `packages: write`) only happens after everything else is green.

**13.** Long-lived keys can leak (logs, forks, a compromised action), don't expire, and are hard to rotate and audit. With OIDC, GitHub mints a short-lived token per run; AWS exchanges it for temporary role credentials. The role's trust policy should require `aud = sts.amazonaws.com` and restrict `sub` to the exact repo and context, for example `repo:my-org/foodrun:environment:prod`, so other repos, branches or forks can't assume it.

## D. Bundles
**14.** Add under `targets:`:
```yaml
  test:
    mode: production
    workspace:
      host: https://adb-3333333333333333.33.azuredatabricks.net
      root_path: /Workspace/Shared/.bundle/${bundle.name}/${bundle.target}
    run_as: {service_principal_name: <test-sp-id>}
    variables: {catalog: foodrun_test, warehouse_id: test-warehouse-id}
    resources:
      jobs:
        foodrun_daily:
          job_clusters:
            - job_cluster_key: etl
              new_cluster: {num_workers: 4}
```
```
ex14 test target: name=foodrun-daily-test workers=4 catalog=foodrun_test
```

**15.** The job keeps working when the engineer leaves or loses access, permissions are scoped to what the job needs rather than a person's broad rights, audit logs show the pipeline identity, and nobody's personal credentials sit behind production.

## E. Terraform
**16.** ⚠️ NOT RUN:
```yaml
on:
  schedule: [{cron: "0 1 * * *"}]
permissions: {contents: read, id-token: write}
jobs:
  drift:
    strategy: {matrix: {env: [dev, prod]}}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with: {role-to-assume: "${{ vars.AWS_READONLY_ROLE_ARN }}", aws-region: ap-south-1}
      - uses: hashicorp/setup-terraform@v3
      - working-directory: terraform/envs/${{ matrix.env }}
        run: |
          terraform init -input=false
          set +e; terraform plan -input=false -detailed-exitcode -lock=false; code=$?; set -e
          if [ $code -eq 2 ]; then echo "::error::drift in ${{ matrix.env }}"; exit 1; fi
          exit $code
```
A failing run notifies the team (or post to Slack/Teams). Use a read-only role and `-lock=false` so the check never blocks a real deploy.

**17.** Replace the first statement in `data "aws_iam_policy_document" "etl"` with two:
```hcl
statement {
  sid       = "ReadRaw"
  actions   = ["s3:GetObject"]
  resources = ["${aws_s3_bucket.lake.arn}/raw/*"]
}
statement {
  sid       = "WriteCurated"
  actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]   # Delete only if the job overwrites partitions
  resources = ["${aws_s3_bucket.lake.arn}/curated/*"]
}
```
`terraform plan` in `envs/dev` should show `~ aws_iam_role_policy.etl` updated in place (1 to change). For extra safety add a `Condition` on `s3:prefix` to the `ListBucket` statement.

**18.** Stop. A replacement deletes the old bucket (and fails or loses data if `force_destroy` is on). Either revert the name change, or if the rename is really needed: create the new bucket alongside, copy data (S3 Batch Operations / DataSync), switch consumers, then remove the old one in a later change. If only the Terraform *address* changed (not the real name), use a `moved` block so no replacement happens.

**19.** Destroy works through the dependency graph and stops at the first error with no rollback. The Glue database and IAM role had no dependency on the bucket's contents, so they were deleted; the bucket failed with `BucketNotEmpty`. Result: prod lost its catalog and role but kept its data. With
```hcl
lifecycle { prevent_destroy = true }
```
on `aws_s3_bucket.lake`, `terraform destroy` fails during **planning** ("Instance cannot be destroyed"), before anything is deleted. `prevent_destroy` can't be set from a variable (a known Terraform limitation), so for a shared module you either set it in the module for every environment (dev then removes the bucket with `terraform state rm` and a manual delete), or keep the bucket outside the module in prod. Also deny `s3:DeleteBucket` to the prod pipeline role.

## F. Environments and release
**20.** See `ex20_promotion_rule` in the solutions script: it looks for a history entry with `env == lower`, the same digest and `smoke == "passed"`.
```
ex20 promotion: {('sha256:aaa', 'prod'): True, ('sha256:bbb', 'test'): False}
```

**21.** Expand → migrate → contract:
1. Add `gross_amount` (nullable); the producer writes **both** columns.
2. Backfill `gross_amount` for history (idempotent, by partition).
3. Move each consumer (dashboards, feature job) to `gross_amount`, one by one; announce a deprecation date for `amount` (data contract, Ch 20).
4. Check query logs / lineage that nothing reads `amount` any more.
5. Drop `amount` in a later release. Alternatively, expose a view that keeps the old name during the transition.

**22.** Personal. A good write-up: what you broke, which stage caught it, the exact error line, and what would have happened in production without that stage.

---

**Next:** [12: Interview Questions](12-interview-questions.md)
