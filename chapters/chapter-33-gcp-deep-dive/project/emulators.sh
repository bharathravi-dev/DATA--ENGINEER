#!/usr/bin/env bash
# Start or stop the local GCP emulators used by the labs.
#   ./emulators.sh up     Pub/Sub :8085 and Bigtable :8086 (Google's emulator image), Cloud Storage :9023
#   ./emulators.sh down
# Needs Docker. Set DOCKER="sudo docker" if your user can't run docker directly.
set -euo pipefail
cd "$(dirname "$0")"
DOCKER="${DOCKER:-docker}"
IMAGE=gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators
case "${1:-up}" in
  up)
    $DOCKER rm -f foodrun-pubsub foodrun-bigtable >/dev/null 2>&1 || true
    $DOCKER run -d --name foodrun-pubsub -p 8085:8085 "$IMAGE" \
      gcloud beta emulators pubsub start --host-port=0.0.0.0:8085 --project=foodrun-local >/dev/null
    $DOCKER run -d --name foodrun-bigtable -p 8086:8086 "$IMAGE" \
      gcloud beta emulators bigtable start --host-port=0.0.0.0:8086 >/dev/null
    if ! curl -s localhost:9023 >/dev/null 2>&1; then
      nohup gcp-storage-emulator start --host=localhost --port=9023 --in-memory > results/gcs_emulator.log 2>&1 &
    fi
    for i in $(seq 1 60); do
      if $DOCKER logs foodrun-pubsub 2>&1 | grep -q "Server started" && \
         $DOCKER logs foodrun-bigtable 2>&1 | grep -q "emulator running"; then
        echo "emulators up: pubsub localhost:8085, bigtable localhost:8086, storage localhost:9023"; exit 0
      fi
      sleep 1
    done
    echo "emulators did not start in 60 s"; exit 1 ;;
  down)
    $DOCKER rm -f foodrun-pubsub foodrun-bigtable >/dev/null 2>&1 || true
    pkill -f "gcp-storage-emulator start" || true
    echo "emulators stopped" ;;
esac
