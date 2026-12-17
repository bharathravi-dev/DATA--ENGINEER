#!/usr/bin/env bash
# Start a local Apache Cassandra 5.0 cluster from the official tarball (no Docker).
#   ./cassandra/start_cluster.sh        1 node  on 127.0.0.1 (enough for lessons 02, 03, mini project)
#   ./cassandra/start_cluster.sh 3      3 nodes on 127.0.0.1-3 (lesson 04, consistency levels)
# Needs Java 11 or 17 (Cassandra 5.0's supported JDKs; this script also allows newer JDKs, see JDK note below).
# macOS: 127.0.0.2 and .3 need loopback aliases first:  sudo ifconfig lo0 alias 127.0.0.2 up; sudo ifconfig lo0 alias 127.0.0.3 up
set -euo pipefail
cd "$(dirname "$0")/.."
NODES="${1:-1}"
VER=5.0.9
WORK="$PWD/work"
TGZ="$WORK/apache-cassandra-$VER-bin.tar.gz"
HOME_DIR="$WORK/apache-cassandra-$VER"
mkdir -p "$WORK"
if [ ! -d "$HOME_DIR" ]; then
  if [ ! -f "$TGZ" ]; then
    echo "Downloading Cassandra $VER (~55 MB)..."
    curl -fL -o "$TGZ.part" "https://archive.apache.org/dist/cassandra/$VER/apache-cassandra-$VER-bin.tar.gz"
    mv "$TGZ.part" "$TGZ"
  fi
  tar xzf "$TGZ" -C "$WORK"
fi
# JDK note: Cassandra 5.0 officially supports Java 11 and 17. With a newer JDK this flag lets it start anyway
# (the course labs ran this way on Java 21). Prefer installing Java 17 for anything beyond learning.
export CASSANDRA_JDK_UNSUPPORTED=true
JV=$(java -version 2>&1 | awk -F'"' '/version/ {split($2, v, "."); print v[1]; exit}')
if [ "${JV:-17}" -ge 18 ]; then export JVM_EXTRA_OPTS="${JVM_EXTRA_OPTS:-} -Djava.security.manager=allow"; fi
for i in $(seq 1 "$NODES"); do
  N="$WORK/node$i"
  IP="127.0.0.$i"
  if [ -f "$N/pid" ] && kill -0 "$(cat "$N/pid")" 2>/dev/null; then echo "node $i already running"; continue; fi
  if [ ! -d "$N/conf" ]; then
    mkdir -p "$N"
    cp -r "$HOME_DIR/conf" "$N/conf"
    python3 - "$N" "$IP" "$NODES" <<'PY'
import re, sys
n, ip, nodes = sys.argv[1], sys.argv[2], int(sys.argv[3])
p = f"{n}/conf/cassandra.yaml"
y = open(p).read()
seeds = "127.0.0.1"
rep = {
    r"^cluster_name:.*": "cluster_name: 'FoodRun Cluster'",
    r"^num_tokens:.*": "num_tokens: 16",
    r"^listen_address:.*": f"listen_address: {ip}",
    r"^rpc_address:.*": f"rpc_address: {ip}",
    r'- seeds: ".*"': f'- seeds: "{seeds}:7000"',
    r"^# data_file_directories:.*": f"data_file_directories:\n  - {n}/data",
    r"^# commitlog_directory:.*": f"commitlog_directory: {n}/commitlog",
    r"^# saved_caches_directory:.*": f"saved_caches_directory: {n}/saved_caches",
    r"^# hints_directory:.*": f"hints_directory: {n}/hints",
    r"^# cdc_raw_directory:.*": f"cdc_raw_directory: {n}/cdc_raw",
    r"^endpoint_snitch:.*": "endpoint_snitch: SimpleSnitch",
}
for k, v in rep.items():
    y, c = re.subn(k, v, y, count=1, flags=re.M)
open(p, "w").write(y)
env = f"{n}/conf/cassandra-env.sh"
e = open(env).read()
e = e.replace('JMX_PORT="7199"', f'JMX_PORT="{7198 + int(ip.split(".")[-1])}"')
e = "MAX_HEAP_SIZE=512M\n" + e
open(env, "w").write(e)
PY
  fi
  echo "starting node $i on $IP"
  ROOT_FLAG=""; [ "$(id -u)" = "0" ] && ROOT_FLAG="-R"   # containers often run as root
  CASSANDRA_CONF="$N/conf" CASSANDRA_LOG_DIR="$N/logs" "$HOME_DIR/bin/cassandra" $ROOT_FLAG -p "$N/pid" > "$N/start.out" 2>&1
  # nodes must join one at a time
  for _ in $(seq 1 90); do
    if grep -q "Starting listening for CQL clients" "$N/logs/system.log" 2>/dev/null; then break; fi
    sleep 2
  done
  grep -q "Starting listening for CQL clients" "$N/logs/system.log" || { echo "node $i did not start, see $N/logs/system.log"; exit 1; }
done
echo "Cluster up. cqlsh: $HOME_DIR/bin/cqlsh 127.0.0.1   status: CASSANDRA_CONF=$WORK/node1/conf $HOME_DIR/bin/nodetool -p 7199 status"
