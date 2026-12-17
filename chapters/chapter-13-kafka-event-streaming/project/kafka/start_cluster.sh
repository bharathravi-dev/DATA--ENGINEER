#!/usr/bin/env bash
# Start a local 3-node Apache Kafka cluster in KRaft mode (no ZooKeeper).
#   ./kafka/start_cluster.sh        # download Kafka once (~130 MB) into work/, format, start 3 nodes
#   ./kafka/stop_cluster.sh         # stop them (data kept in work/kafka-data; delete it for a clean start)
# Each node is both controller and broker ("combined" mode, fine for learning; production separates them).
#   node 1: broker localhost:9092  controller localhost:19092
#   node 2: broker localhost:9093  controller localhost:19093
#   node 3: broker localhost:9094  controller localhost:19094
# Needs Java 17+ (Kafka 4.x). Uses ~1.5 GB RAM in total.
set -euo pipefail
cd "$(dirname "$0")/.."
KAFKA_VERSION="${KAFKA_VERSION:-4.1.1}"
WORK="$PWD/work"
KAFKA_HOME="${KAFKA_HOME:-$WORK/kafka_2.13-$KAFKA_VERSION}"
DATA="$WORK/kafka-data"
mkdir -p "$WORK"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi

if [[ ! -x "$KAFKA_HOME/bin/kafka-server-start.sh" ]]; then
  echo "Downloading Kafka $KAFKA_VERSION ..."
  curl -fSL "https://archive.apache.org/dist/kafka/$KAFKA_VERSION/kafka_2.13-$KAFKA_VERSION.tgz" -o "$WORK/kafka.tgz"
  tar xzf "$WORK/kafka.tgz" -C "$WORK" && rm -f "$WORK/kafka.tgz"
fi

VOTERS="1@localhost:19092,2@localhost:19093,3@localhost:19094"
CLUSTER_ID_FILE="$DATA/cluster.id"
mkdir -p "$DATA"
[[ -f "$CLUSTER_ID_FILE" ]] || "$KAFKA_HOME/bin/kafka-storage.sh" random-uuid > "$CLUSTER_ID_FILE"
CLUSTER_ID=$(cat "$CLUSTER_ID_FILE")

for id in 1 2 3; do
  port=$((9091 + id)); cport=$((19091 + id))
  cfg="$DATA/node$id.properties"
  cat > "$cfg" <<CFG
process.roles=broker,controller
node.id=$id
controller.quorum.voters=$VOTERS
listeners=PLAINTEXT://localhost:$port,CONTROLLER://localhost:$cport
advertised.listeners=PLAINTEXT://localhost:$port
controller.listener.names=CONTROLLER
listener.security.protocol.map=PLAINTEXT:PLAINTEXT,CONTROLLER:PLAINTEXT
inter.broker.listener.name=PLAINTEXT
log.dirs=$DATA/node$id
num.partitions=3
default.replication.factor=3
min.insync.replicas=2
offsets.topic.replication.factor=3
transaction.state.log.replication.factor=3
transaction.state.log.min.isr=2
group.initial.rebalance.delay.ms=0
log.retention.check.interval.ms=5000
log.cleaner.backoff.ms=2000
CFG
  if [[ ! -f "$DATA/node$id/meta.properties" ]]; then
    "$KAFKA_HOME/bin/kafka-storage.sh" format -t "$CLUSTER_ID" -c "$cfg" > /dev/null
  fi
  if [[ -f "$DATA/node$id.pid" ]] && kill -0 "$(cat "$DATA/node$id.pid")" 2>/dev/null; then
    echo "node $id already running"; continue
  fi
  KAFKA_HEAP_OPTS="-Xmx384m -Xms384m" LOG_DIR="$DATA/logs$id" nohup "$KAFKA_HOME/bin/kafka-server-start.sh" "$cfg" > "$DATA/node$id.out" 2>&1 &
  echo $! > "$DATA/node$id.pid"
done

echo -n "Waiting for the cluster"
for _ in $(seq 1 60); do
  if "$KAFKA_HOME/bin/kafka-broker-api-versions.sh" --bootstrap-server localhost:9092,localhost:9093,localhost:9094 2>/dev/null | grep -c "^localhost" | grep -q 3; then
    echo " ready: 3 brokers on localhost:9092,9093,9094"; exit 0
  fi
  echo -n "."; sleep 2
done
echo " timed out; see $DATA/node*.out"; exit 1
