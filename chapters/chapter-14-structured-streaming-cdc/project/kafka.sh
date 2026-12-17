#!/usr/bin/env bash
# Start/stop the local 3-node Kafka cluster from Chapter 13 (shared, so Kafka is downloaded only once).
#   ./kafka.sh start | stop | stop --clean
set -euo pipefail
cd "$(dirname "$0")"
CH13="../../chapter-13-kafka-event-streaming/project/kafka"
case "${1:-start}" in
  start) "$CH13/start_cluster.sh" ;;
  stop)  "$CH13/stop_cluster.sh" "${2:-}" ;;
  *) echo "usage: ./kafka.sh start|stop [--clean]"; exit 1 ;;
esac
