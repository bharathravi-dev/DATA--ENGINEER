# 15: Cloud & Data Engineering CLIs

## What you'll learn
- Cloud storage from the command line: **AWS** (`aws s3`), **Azure** (`az storage` / `azcopy`), **GCP** (`gcloud storage` / `gsutil`)
- Authentication without leaking keys: profiles, SSO, instance roles
- The **Databricks CLI** (workspace, jobs, files, secrets)
- `jq` with cloud CLI JSON output
- Docker commands every data engineer needs
- A quick reference for `hdfs dfs`, `kafka-*` and `psql`/`sqlcmd` from the shell

> These commands need cloud accounts or installed tools, so they're shown in `bash` blocks (not run here). Practise in the free browser shells: AWS CloudShell, Azure Cloud Shell, Google Cloud Shell and the Databricks web terminal.

---

## 1. AWS CLI

```bash
aws --version
aws configure sso                    # recommended: SSO login (or `aws configure` for access keys)
aws sts get-caller-identity          # "who am I?" (always check this before running destructive commands)
export AWS_PROFILE=data-dev          # pick a profile from ~/.aws/config
```
### S3
```bash
aws s3 ls                                               # buckets
aws s3 ls s3://my-lake/bronze/orders/ --recursive --human-readable --summarize
aws s3 cp orders.csv s3://my-lake/landing/orders/dt=2026-03-01/
aws s3 cp s3://my-lake/landing/orders/dt=2026-03-01/orders.csv - | head    # stream to stdout (- = stdout)
aws s3 cp ./exports s3://my-lake/landing/ --recursive --exclude "*" --include "*.csv"
aws s3 sync ./dags s3://my-airflow-bucket/dags/ --delete --dryrun          # mirror (like rsync); preview first!
aws s3 mv s3://my-lake/landing/f.csv s3://my-lake/archive/f.csv
aws s3 rm s3://my-lake/tmp/ --recursive                 # ⚠️ no recycle bin (unless versioning is on)
aws s3api head-object --bucket my-lake --key landing/f.csv       # metadata: size, ETag, last modified
```
| Concept | Note |
|---|---|
| `s3://bucket/prefix/` | S3 has no real folders: "folders" are key prefixes |
| `sync` vs `cp --recursive` | `sync` only copies new or changed files |
| Auth on EC2/EMR/Glue/Lambda | **Instance/execution roles**: no keys needed on the machine |
| `--dryrun` | Preview `sync`/`cp`/`rm` operations |
| `--profile`, `--region` | Per-command overrides |

### Other AWS services you'll script
```bash
aws glue start-job-run --job-name orders_etl --arguments '{"--run_date":"2026-03-01"}'
aws emr list-clusters --active
aws athena start-query-execution --query-string "SELECT COUNT(*) FROM lake.orders" \
    --work-group primary --query 'QueryExecutionId' --output text
aws logs tail /aws/lambda/ingest-orders --follow        # CloudWatch logs, like tail -f
```

---

## 2. Azure CLI & AzCopy

```bash
az login                                  # browser / device-code login
az account show --output table            # which subscription am I in?
az account set --subscription "data-dev"

# ADLS Gen2 / Blob (use --auth-mode login: Entra ID instead of account keys)
az storage fs file list --account-name mylake --file-system bronze --path orders --auth-mode login --output table
az storage blob upload --account-name mylake --container-name landing \
    --name orders/dt=2026-03-01/orders.csv --file orders.csv --auth-mode login
az storage blob download --account-name mylake --container-name landing \
    --name orders/dt=2026-03-01/orders.csv --file ./orders.csv --auth-mode login

# AzCopy: fast bulk copies and syncs
azcopy login
azcopy copy "./exports/*" "https://mylake.dfs.core.windows.net/landing/orders/" --recursive
azcopy sync "./dags" "https://mylake.blob.core.windows.net/airflow/dags" --delete-destination=true

az datafactory pipeline create-run --factory-name adf-dev --resource-group rg-data --name pl_orders
```

---

## 3. Google Cloud CLI

```bash
gcloud auth login
gcloud config set project my-data-project
gcloud storage ls gs://my-lake/bronze/orders/
gcloud storage cp orders.csv gs://my-lake/landing/orders/dt=2026-03-01/
gcloud storage rsync ./dags gs://us-central1-composer-bucket/dags --recursive --delete-unmatched-destination-objects
gsutil -m cp -r ./exports gs://my-lake/landing/          # older tool; -m = parallel
bq query --use_legacy_sql=false 'SELECT COUNT(*) FROM practice.orders'
gcloud dataproc jobs submit pyspark job.py --cluster=etl-dev --region=asia-south1 -- --run-date 2026-03-01
```

---

## 4. Databricks CLI

```bash
# install: brew install databricks  (or the curl install script from the docs)
databricks auth login --host https://adb-1234567890.12.azuredatabricks.net    # OAuth; creates a profile in ~/.databrickscfg
databricks current-user me
databricks workspace list /Users/asha@company.com
databricks workspace import ./notebooks/etl.py /Users/asha@company.com/etl --language PYTHON --overwrite
databricks fs ls dbfs:/Volumes/main/practice/raw/
databricks fs cp ./orders.csv dbfs:/Volumes/main/practice/raw/orders.csv
databricks jobs list --output json | jq -r '.[] | "\(.job_id)\t\(.settings.name)"'
databricks jobs run-now 123456 --json '{"job_parameters": {"run_date": "2026-03-01"}}'
databricks secrets create-scope etl
databricks secrets put-secret etl db-password          # prompts for the value (never put it on the command line)
databricks bundle validate && databricks bundle deploy -t dev      # Asset Bundles (CI/CD: syllabus chapter 6/12)
```

---

## 5. jq + cloud output

Most cloud CLIs can return JSON (`--output json`), so jq (file 05) turns them into scriptable tools:
```bash
aws s3api list-objects-v2 --bucket my-lake --prefix landing/ \
  | jq -r '.Contents[] | select(.Size == 0) | .Key'                 # empty files that landed

aws emr list-clusters --active | jq -r '.Clusters[] | "\(.Id) \(.Name) \(.Status.State)"'

az storage blob list --account-name mylake --container-name landing --auth-mode login \
  | jq '[.[] | .properties.contentLength] | add'                    # total bytes in a container
```
Many CLIs also have a built-in query language: `aws … --query 'Contents[].Key' --output text` (JMESPath), `az … --query "[].name" -o tsv`.

---

## 6. Docker essentials

Data tools (Airflow, Kafka, Postgres, Spark) are usually run locally with Docker (the full treatment is in syllabus chapter 12):
```bash
docker run -d --name pg -e POSTGRES_PASSWORD=practice -p 5432:5432 postgres:16    # run a container in the background
docker ps                                 # running containers  (-a: include stopped ones)
docker logs -f pg                         # follow a container's logs
docker exec -it pg psql -U postgres       # a shell / command inside a running container
docker exec -it pg bash
docker stop pg && docker rm pg            # stop + remove
docker images                             # local images
docker build -t orders-etl:1.0 .          # build an image from a Dockerfile
docker run --rm -v "$PWD/data:/data" orders-etl:1.0 --run-date 2026-03-01   # mount a folder, pass arguments
docker compose up -d                      # start a multi-container stack (Airflow, Kafka…)
docker compose logs -f airflow-scheduler
docker compose down
docker system df / docker system prune    # disk usage / clean up (careful)
```
A minimal Dockerfile for the Chapter 2 mini project:
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY project/ /app/
RUN useradd -m etl && chown -R etl /app
USER etl
ENTRYPOINT ["python", "-m", "etl.pipeline"]
CMD ["--config", "config.json"]
```

---

## 7. Other data CLIs (quick reference)

```bash
# HDFS
hdfs dfs -ls /data ; hdfs dfs -put f.csv /data/landing/ ; hdfs dfs -cat /data/f.csv | head ; hdfs dfs -rm -r /tmp/x

# Kafka (the scripts ship with Kafka)
kafka-topics.sh --bootstrap-server localhost:9092 --list
kafka-topics.sh --bootstrap-server localhost:9092 --create --topic orders --partitions 3 --replication-factor 1
kafka-console-producer.sh --bootstrap-server localhost:9092 --topic orders < events.jsonl
kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders --from-beginning --max-messages 5
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group orders-etl   # consumer lag!

# Databases from the shell (Chapter 1)
psql "$PG_URL" -c "SELECT COUNT(*) FROM orders" -t -A      # -t -A: just the value, handy in scripts
psql "$PG_URL" -c "\copy orders TO 'orders.csv' CSV HEADER"
mysql -h host -u user -p -e "SELECT COUNT(*) FROM practice.orders"
sqlcmd -S server -d db -Q "SELECT COUNT(*) FROM dbo.orders" -h -1
duckdb -c "SELECT status, COUNT(*) FROM 'orders.csv' GROUP BY status"     # SQL directly on files!
```
**Row-count reconciliation in one line:**
```bash
src=$(psql "$SRC_URL" -t -A -c "SELECT COUNT(*) FROM orders WHERE order_date='2026-03-01'")
tgt=$(databricks sql … )   # or a count from your target
[[ "$src" == "$tgt" ]] && echo "counts match: $src" || { echo "MISMATCH src=$src tgt=$tgt" >&2; exit 1; }
```

---

## Common mistakes
1. Running destructive commands in the wrong account or subscription (check `aws sts get-caller-identity` / `az account show` first)
2. Long-lived access keys in `~/.aws/credentials` or scripts instead of SSO and instance roles
3. `sync --delete` without a dry run
4. Secrets passed as command-line arguments (they're visible in `ps` and history)
5. Forgetting that S3/ADLS "folders" are just prefixes
6. Huge recursive listings without filters (slow, and they cost API calls)

## Interview questions
1. How do you copy a local folder to S3 / ADLS / GCS, copying only what changed?
2. How do you authenticate the AWS CLI on an EMR cluster? *(The instance profile role: no keys.)*
3. How would you find the empty files in an S3 prefix from the shell?
4. How do you trigger a Databricks job with parameters from the CLI?
5. `docker run` vs `docker exec`?
6. How do you check Kafka consumer lag from the command line?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#15-cloud-and-data-cli))
1. In AWS CloudShell (or Azure/GCP Cloud Shell), create a bucket or container, upload the four landing files under `landing/orders/`, and list them recursively.
2. Write a `jq` filter for `aws s3api list-objects-v2` output that prints `key<TAB>size` for objects larger than 1 MB.
3. Write the `docker run` command that starts PostgreSQL 16 with the Chapter 1 practice data loaded (hint: mount `sample-data/postgresql.sql` into `/docker-entrypoint-initdb.d/`).
4. Use `duckdb` (if installed) to answer: revenue per status in `practice-data/orders.csv` (hint: `TRY_CAST(amount AS INT)`).

**Next:** [16-git-advanced.md](16-git-advanced.md)
