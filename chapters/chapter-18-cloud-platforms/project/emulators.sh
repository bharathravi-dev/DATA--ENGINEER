#!/usr/bin/env bash
# Start / stop the local cloud emulators used by the Chapter 18 labs.
#   ./emulators.sh start     moto (AWS: S3, IAM, Glue, Kinesis) on :5000 and Azurite (Azure Blob) on :10000
#   ./emulators.sh stop
#   ./emulators.sh status
# Needs: pip install -r requirements.txt (moto[server]) and Node.js (npx azurite, downloaded on first use).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p work/logs work/azurite
up() { curl -s -o /dev/null --max-time 1 "$1"; }
case "${1:-status}" in
  start)
    if ! up http://127.0.0.1:5000/moto-api/; then
      nohup moto_server -H 127.0.0.1 -p 5000 > work/logs/moto.log 2>&1 &
      echo $! > work/moto.pid
    fi
    if ! up http://127.0.0.1:10000/; then
      AZ=${AZURITE_BIN:-npx --yes azurite@3}
      nohup $AZ --silent --skipApiVersionCheck --disableTelemetry --location work/azurite --blobHost 127.0.0.1 --queueHost 127.0.0.1 --tableHost 127.0.0.1 \
        > work/logs/azurite.log 2>&1 &
      echo $! > work/azurite.pid
    fi
    for i in $(seq 1 60); do
      if up http://127.0.0.1:5000/moto-api/ && curl -s -o /dev/null --max-time 1 http://127.0.0.1:10000/; then
        echo "emulators up: moto http://127.0.0.1:5000  azurite http://127.0.0.1:10000"; exit 0; fi
      sleep 1
    done
    echo "emulators did not start, see work/logs/"; exit 1 ;;
  stop)
    for f in work/moto.pid work/azurite.pid; do
      [ -f "$f" ] && { pkill -P "$(cat "$f")" 2>/dev/null || true; kill "$(cat "$f")" 2>/dev/null || true; rm -f "$f"; }
    done
    echo "stopped" ;;
  status)
    up http://127.0.0.1:5000/moto-api/ && echo "moto: up" || echo "moto: down"
    curl -s -o /dev/null --max-time 1 http://127.0.0.1:10000/ && echo "azurite: up" || echo "azurite: down" ;;
esac
