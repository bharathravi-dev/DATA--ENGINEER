#!/usr/bin/env bash
# Run the FoodRun HiveQL files on the official Apache Hive 4 Docker image.
#
#   ./run_local.sh              # first: generates data/generated/ (needed here)
#   ./run_hive_docker.sh        # start Hive, load the data, run 00-03, then remove the container
#   ./run_hive_docker.sh --keep # same, but leave the container running so you can explore:
#                               #   docker exec -it hive4 beeline -u 'jdbc:hive2://localhost:10000/'
#
# Needs: Docker, about 1-2 GB of free memory, and an internet connection the
# first time (to download the image).
#
# Tested end to end on apache/hive:4.0.0 (2026-12-13): all four .hql files ran,
# including 03_acid_optional.hql. What that run confirmed:
#   - SERVICE_NAME=hiveserver2 starts HiveServer2 with an embedded metastore
#     (Tez engine, warehouse at file:/opt/hive/data/warehouse)
#   - paths like /tmp/foodrun/raw are read from the container's local disk
#     (no separate HDFS), so docker cp is enough to "upload" the data
#   - startup fitted inside the 3-minute wait loop below
# If it fails on your machine, check free memory and that port 10000 is free.
set -euo pipefail
cd "$(dirname "$0")"

IMAGE=apache/hive:4.0.0
NAME=hive4
JDBC='jdbc:hive2://localhost:10000/'
KEEP=no
[[ "${1:-}" == "--keep" ]] && KEEP=yes

if [[ ! -d data/generated ]]; then
  echo "data/generated/ is missing. Run ./run_local.sh first." >&2
  exit 1
fi

mkdir -p results
OUT=results/hive_output.txt
: > "$OUT"

echo "== Step 1: start HiveServer2 in a container called $NAME =="
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -p 10000:10000 -p 10002:10002 \
  --env SERVICE_NAME=hiveserver2 "$IMAGE"

echo "== Step 2: wait until Beeline can connect =="
for i in $(seq 1 36); do
  if docker exec "$NAME" beeline -u "$JDBC" -e 'show databases;' >/dev/null 2>&1; then
    echo "HiveServer2 is ready (after about $((i * 5)) seconds)."
    break
  fi
  if [[ $i -eq 36 ]]; then
    echo "HiveServer2 did not start in 3 minutes. See: docker logs $NAME" >&2
    exit 1
  fi
  sleep 5
done

echo "== Step 3: copy the data and the .hql files into the container =="
docker exec "$NAME" mkdir -p /tmp/foodrun
docker cp data/generated "$NAME":/tmp/foodrun/raw      # -> /tmp/foodrun/raw/order_date=.../orders.csv
docker cp data/orders_sample.csv "$NAME":/tmp/foodrun/orders_sample.csv
docker cp hive "$NAME":/tmp/foodrun/hive
docker exec "$NAME" ls /tmp/foodrun /tmp/foodrun/raw

run_hql() {
  echo
  echo "== Running $1 ==" | tee -a "$OUT"
  docker exec "$NAME" beeline -u "$JDBC" -f "/tmp/foodrun/hive/$1" 2>&1 | tee -a "$OUT"
}

echo "== Step 4: run the HiveQL =="
run_hql 00_hiveql_basics.hql
run_hql 01_create_tables.hql
run_hql 02_queries.hql
run_hql 03_acid_optional.hql || echo "03_acid_optional.hql failed: ACID is optional, see lesson 10 section 8." | tee -a "$OUT"

echo
echo "All output was saved to $OUT"
echo "Compare it with the expected results in 14-mini-project-foodrun-orders.md."

if [[ "$KEEP" == yes ]]; then
  echo "Container $NAME is still running. Stop it with: docker rm -f $NAME"
else
  docker rm -f "$NAME" >/dev/null
  echo "Container $NAME removed."
fi
