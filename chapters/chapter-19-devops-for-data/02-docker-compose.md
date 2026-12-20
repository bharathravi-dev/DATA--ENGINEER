# 02: Docker Compose, Running a Local Stack

> Compose describes several containers, their network, volumes and secrets in one YAML file, so `docker compose up` gives you a working local platform. This lesson runs FoodRun's ETL against a Postgres "warehouse", runs integration tests on the same network, and shows what survives a restart.

## What you'll learn
- Services, networks, volumes, secrets, profiles in `docker-compose.yml`
- Healthchecks and `depends_on: condition: service_healthy`
- One-off jobs with `docker compose run`
- Using Compose for local Kafka, Airflow and Spark

**Lab:** [project/labs/lab_02_docker_compose.py](project/labs/lab_02_docker_compose.py) · output [results/labs/lab_02_docker_compose.txt](project/results/labs/lab_02_docker_compose.txt) · file [project/compose/docker-compose.yml](project/compose/docker-compose.yml)

---

## 1. The file
```yaml
name: foodrun
services:
  postgres:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: foodrun
      POSTGRES_USER: foodrun
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_password     # secret from a file, not a plain env var
    secrets: [pg_password]
    volumes:
      - pgdata:/var/lib/postgresql/data                     # named volume: data survives container restarts
    ports:
      - "127.0.0.1:55432:5432"                              # only reachable from this machine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U foodrun -d foodrun"]
      interval: 2s
      retries: 30

  etl:
    image: foodrun-etl:${ETL_TAG:-1.0.0}
    build: ../app
    depends_on:
      postgres: {condition: service_healthy}
    environment:
      FOODRUN_DSN: postgresql://foodrun:${PG_PASSWORD:-local-dev-only}@postgres:5432/foodrun
    volumes: ["../work/data:/data:ro"]
    profiles: [job]                                         # not started by "up"; run it on demand

  tests:
    image: python:3.12-slim
    ...
    profiles: [test]

secrets:
  pg_password: {file: ../work/pg_password.txt}
volumes:
  pgdata:
```
Key ideas:
- **Service names are DNS names.** Compose creates a network (`foodrun_default`) and the ETL connects to `postgres:5432`. Inside the network you use the container port (5432); `ports:` only publishes it to your machine (55432 here, bound to 127.0.0.1 so the rest of your Wi-Fi can't reach it).
- **Healthchecks + `condition: service_healthy`.** Plain `depends_on` only waits until the container *started*, not until Postgres accepts connections. The race where "the job fails on the first run but works on the second" is almost always this.
- **Named volume `pgdata`** keeps the database across `down`/`up`. `down -v` deletes it. A bind mount (`../work/data:/data`) maps a host folder, which is good for input files and code.
- **Secrets as files.** The official Postgres image reads `POSTGRES_PASSWORD_FILE`. Files under `/run/secrets` don't show up in `docker inspect` the way env vars do. The password file is git-ignored under `work/`.
- **`${VAR:-default}`** substitutes from your shell or a `.env` file next to the compose file. Commit a `.env.example`, never the `.env`.
- **Profiles** keep on-demand services (jobs, test runners, admin UIs) out of a plain `up`.

## 2. What the lab ran
```
$ docker compose up -d --wait postgres
   Container foodrun-postgres-1 Healthy
$ docker compose --profile job run --rm etl --input /data/orders_2026-03-01.csv     (twice)
  {"event": "parsed", ... "rows": 4, "rejected": 0, "cells": 2}
  {"event": "loaded", "env": "compose", "cells": 2}
$ psql ... SELECT order_date, city, orders, revenue FROM daily_city_revenue
   2026-03-01 | Delhi |      1 |   70.00
   2026-03-01 | Pune  |      2 |  150.00
```
The job ran twice and the table still has one row per city: the upsert on `(order_date, city)` makes it **idempotent**, which is the property every retry and backfill relies on (Ch 16).

Then the integration tests ran **inside** the compose network, against the real database:
```
$ docker compose --profile test run --rm tests
  5 passed in 0.32s
```
Unit tests (lesson 04) check logic with no database. Integration tests check the SQL, the driver and the upsert against a real Postgres. Compose (locally) and CI service containers (lesson 04) make that cheap.

Finally `down -v` removed the containers, the network and the volume, which gives a clean slate for the next run.

## 3. Compose commands
```bash
docker compose up -d                 # start the default services in the background
docker compose up -d --wait          # ...and wait until healthchecks pass
docker compose ps                    # status, including (healthy)
docker compose logs -f postgres      # follow one service's logs
docker compose run --rm etl --input /data/x.csv    # one-off container, removed afterwards
docker compose exec postgres psql -U foodrun       # command in a running container
docker compose down                  # stop and remove containers + network (volumes kept)
docker compose down -v               # ...and volumes
docker compose config                # the fully resolved file (variables substituted): debug with this
```

## 4. Compose for the tools in this course
You've already run several of these tools from tarballs or pip in earlier chapters. In a team, a compose file is how everyone gets the same local stack:
| Stack | Typical compose setup | Notes |
|---|---|---|
| Kafka (Ch 13) | `apache/kafka` image in KRaft mode, 1 or 3 brokers, plus Kafka UI or Redpanda Console | Advertised listeners are the classic pitfall: `PLAINTEXT://kafka:9092` for containers, `localhost:9094` for your laptop |
| Airflow (Ch 16) | The official `docker-compose.yaml` from the Airflow docs: api-server, scheduler, dag-processor, triggerer, Postgres | Heavy (4+ GB RAM). `airflow standalone` (Ch 16) is lighter for learning ⚠️ VERIFY file name and services for your Airflow version |
| Spark (Ch 8) | `spark` or `bitnami/spark` image with a master and workers | Usually local mode in one container is enough for development |
| Postgres / MySQL | Official images with an init script in `/docker-entrypoint-initdb.d/` | Seed test data on first start |
| MinIO / LocalStack / Azurite | S3-, AWS- or Azure-compatible emulators (Ch 18 used moto and Azurite directly) | Lets cloud code run offline |

These aren't run in this chapter (they'd need large images); the pattern is the same as the FoodRun file.

## 5. Where Compose stops
Compose runs containers on **one machine**. It has no self-healing across nodes, rolling deploys, autoscaling or scheduling. For production you use Kubernetes (lesson 03), a managed container service (ECS, Azure Container Apps, Cloud Run) or the platform's own jobs (Databricks, Glue, MWAA). Compose stays the tool for local development and CI integration tests.

## 6. Interview answer
> "I use Compose for local development and integration tests. Each dependency is a service with a healthcheck, the app waits with `condition: service_healthy`, services find each other by name on the compose network, data lives in named volumes and secrets come from files that aren't committed. For FoodRun the ETL image ran against Postgres twice with the same result because the load is an upsert, and the integration tests ran inside the same network. Compose is single-host, so production runs on Kubernetes or a managed service."

---

**Next:** [03: Kubernetes for Data Engineers (Awareness Level)](03-kubernetes-awareness.md)
