# 01: Docker, Images and Containers

> A container packages your job with exactly the Python, libraries and OS packages it needs, so it runs the same on your laptop, in CI and in production. This lesson builds FoodRun's ETL image twice, once naively and once properly, and measures the difference.

## What you'll learn
- Image vs container, layers, registries, tags and digests
- Writing a Dockerfile: base image, layer order, cache, `.dockerignore`
- Multi-stage builds, non-root users, secrets at build time
- Running a container: volumes for data, environment variables for configuration

**Lab:** [project/labs/lab_01_docker_images.py](project/labs/lab_01_docker_images.py) · output [results/labs/lab_01_docker_images.txt](project/results/labs/lab_01_docker_images.txt)

---

## 1. The words
| Word | Meaning |
|---|---|
| **Image** | A read-only template: a stack of filesystem **layers** plus metadata (entrypoint, user, env). Built from a Dockerfile. |
| **Container** | A running (or stopped) instance of an image, with its own writable layer, process tree and network. Delete it and the writable layer is gone. |
| **Registry** | Where images are stored and pulled from: Docker Hub, GitHub Container Registry (ghcr.io), AWS ECR, Azure ACR, Google Artifact Registry. |
| **Tag** | A movable name: `foodrun-etl:1.0.0`. `latest` is just a tag, not "the newest". |
| **Digest** | The content hash: `foodrun-etl@sha256:c909...`. Immutable. Production should pin a version tag at least, a digest at best. |

A container is **not a VM**: it shares the host's Linux kernel and is isolated with namespaces (what it can see) and cgroups (how much CPU and memory it can use). That's why it starts in milliseconds. On a Mac, Docker Desktop, Colima or OrbStack run a small Linux VM for you.

Why data engineers care:
- Spark, Airflow, Kafka and dbt jobs all run in containers on Kubernetes, ECS, Databricks Container Services or Cloud Run.
- `docker compose up` gives you Kafka, Postgres or Airflow locally in a minute (lesson 02).
- "It works on my machine" stops being a problem when CI and prod run the same image.

## 2. The FoodRun app
The [project/app/](project/app/) folder is a small but real Python package, `foodrun-etl`:
- `transform.py` parses an orders CSV and rejects bad rows with a reason (parse error, non-positive amount, unknown status, duplicate order id). It then sums delivered revenue per day and city. Pure functions, no I/O, easy to unit test.
- `db.py` upserts the result into Postgres on `(order_date, city)`, so a rerun replaces instead of doubling.
- `cli.py` is the entrypoint: `foodrun-etl --input orders.csv [--dsn ...] [--dry-run] [--max-reject-ratio 0.05]`. It logs JSON lines and exits with code 2 when too many rows are rejected, so a scheduler sees the failure.

Configuration comes from the environment (`FOODRUN_DSN`, `FOODRUN_ENV`). That's the [twelve-factor](https://12factor.net/config) rule: the same image in every environment, different config.

## 3. The naive Dockerfile and what's wrong with it
[labs/docker/Dockerfile.naive](project/labs/docker/Dockerfile.naive):
```dockerfile
FROM python:3.12
COPY . /app
WORKDIR /app
RUN pip install .
CMD ["foodrun-etl", "--help"]
```
It works, and it's what most first Dockerfiles look like. The lab measured it against the production image:
```
foodrun-etl:naive  size   1664 MB   runs as root   gcc inside: yes  build-context files in /app: 19
foodrun-etl:1.0.0  size    196 MB   runs as etl    gcc inside: no   build-context files in /app: 0
```
Problems:
1. **Huge base image.** `python:3.12` includes compilers and dev headers. Bigger images pull slower (every autoscaled node pulls it) and have more CVEs for your scanner to report.
2. **Runs as root.** If someone breaks out of your process, they're root inside the container, and closer to the host.
3. **Copies everything.** Source, tests and build files end up in the image. Without a `.dockerignore`, so do `.git`, `.env` files and local data. Secrets in an image layer stay there forever, even if a later layer deletes them.
4. **Bad cache use.** `COPY . /app` before `pip install` means any code change reinstalls every dependency.

## 4. The production Dockerfile
[project/app/Dockerfile](project/app/Dockerfile):
```dockerfile
# ---------- stage 1: build ----------
FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip wheel --wheel-dir /wheels .

# ---------- stage 2: runtime ----------
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 etl
RUN --mount=type=bind,from=build,source=/wheels,target=/wheels \
    pip install --no-cache-dir --no-index --find-links /wheels foodrun-etl
USER etl
WORKDIR /home/etl
ENTRYPOINT ["foodrun-etl"]
CMD ["--help"]
```
What each choice does:
- **Multi-stage build.** Stage 1 builds wheels; stage 2 starts again from a clean slim image and only installs them. Build tools never reach the final image.
- **`--mount=type=bind,from=build`** reads the wheels without copying them into a layer.
- **`--mount=type=cache`** keeps pip's download cache between builds on your machine, without putting it in the image.
- **`--mount=type=secret`** passes a file (here a corporate proxy CA certificate) only for that one `RUN` step. It never lands in a layer or in `docker history`. Use the same mechanism for a private package index token. Never `ARG TOKEN=...` or `ENV TOKEN=...`: both are visible in the image metadata.
- **Non-root user** with a fixed uid (10001), so Kubernetes `runAsNonRoot` can verify it (lesson 03).
- **`ENTRYPOINT` + `CMD`.** The entrypoint is the program; `CMD` gives default arguments that `docker run image --input x` replaces.
- **`PYTHONUNBUFFERED=1`** makes logs appear immediately in `docker logs`.

[.dockerignore](project/app/.dockerignore) keeps tests, caches, virtualenvs, `.git` and `.env` out of the build context. It also makes builds faster, because the context is sent to the builder first.

Base image choice: `-slim` (Debian, small, glibc, works with most wheels) is the usual default. `-alpine` uses musl, so many data libraries (pyarrow, numpy) have to compile, which is slow and sometimes breaks. Distroless and Chainguard images are even smaller and have no shell, which is good for security and harder to debug. Pin the base too (`python:3.12-slim` at minimum, a digest for full reproducibility), and rebuild regularly to pick up security patches.

## 5. Running it
```bash
docker run --rm \
  -v "$PWD/work/data:/data:ro" \
  -e FOODRUN_ENV=lab \
  foodrun-etl:1.0.0 --input /data/orders_2026-03-01.csv --dry-run
```
Lab output:
```
INFO foodrun_etl {"event": "parsed", "env": "lab", "version": "1.0.0", "input": "/data/orders_2026-03-01.csv", "rows": 3, "rejected": 0, "cells": 2}
exit code 0
```
- `--rm` deletes the container when it exits. Without it, stopped containers pile up (`docker ps -a`).
- `-v host:container:ro` mounts data read-only. Containers are ephemeral: anything written inside, outside a volume, is lost.
- `-e` sets environment variables. For secrets, prefer `--env-file` (not committed) or, in production, the orchestrator's secret mechanism.
- The **exit code** matters. Airflow, Kubernetes and CI decide success or failure from it, so `sys.exit(2)` on bad data is a feature.

Commands you'll use daily:
```bash
docker build -t foodrun-etl:1.0.0 app/        # build (BuildKit is the default builder)
docker images / docker image ls               # list images and sizes
docker ps -a                                  # containers, including stopped ones
docker logs -f <container>                    # follow logs
docker exec -it <container> sh                # a shell inside a running container
docker inspect foodrun-etl:1.0.0              # metadata: user, entrypoint, env, layers
docker history foodrun-etl:1.0.0              # layers and the step that created each
docker system df / docker system prune        # disk usage / clean up
```

## 6. Layer cache
Each Dockerfile instruction creates a layer, and BuildKit reuses a layer when its instruction and inputs haven't changed. The lab changed only application code and rebuilt:
```
steps reused from cache: 8; steps re-run: the COPY src layer and everything after it
```
Rule: order steps from least to most frequently changing: base image, OS packages, dependency install, then your code. In a bigger project, copy the lock file (`requirements.txt`, `uv.lock`, `poetry.lock`) and install dependencies **before** copying the source. Then a code change rebuilds in seconds. In CI, use a remote cache (`cache-from: type=gha` in lesson 04, or a registry cache) because CI runners start empty.

## 7. Security and size checklist
- Slim or distroless base, pinned, rebuilt regularly
- Multi-stage build; no compilers, tests or source in the runtime image
- Non-root user with a numeric uid
- No secrets in layers, `ARG` or `ENV`; use BuildKit secrets
- `.dockerignore` excludes `.git`, `.env`, data and tests
- Scan in CI: Trivy, Grype or Docker Scout ⚠️ NOT RUN here (scanners download a vulnerability database)
- One process per container, logs to stdout, config from env

## 8. Interview answer
> "An image is an immutable stack of layers; a container is a running instance of it with a throwaway writable layer. For a Python job I use a multi-stage build on a slim base: build wheels in the first stage, install them into a clean runtime stage, run as a non-root user, keep secrets out of layers with BuildKit secret mounts, and order steps so dependency layers stay cached. On FoodRun that took the image from 1.6 GB running as root to under 200 MB running as uid 10001. The same image then runs in CI and every environment, with config from environment variables and data from volumes."

---

**Next:** [02: Docker Compose, Running a Local Stack](02-docker-compose.md)
