#!/usr/bin/env bash
# Downloads the connector jars the labs need from Maven Central into ../jars (about 140 MB, git-ignored). Paimon needs the Hadoop client jars even for local files..
set -euo pipefail
cd "$(dirname "$0")/.." && mkdir -p jars && cd jars
M=https://repo1.maven.org/maven2
for path in \
  org/apache/flink/flink-sql-connector-kafka/5.1.0-2.2/flink-sql-connector-kafka-5.1.0-2.2.jar \
  org/apache/flink/flink-sql-connector-postgres-cdc/3.7.0-2.2/flink-sql-connector-postgres-cdc-3.7.0-2.2.jar \
  org/apache/paimon/paimon-flink-2.2/2.1.1/paimon-flink-2.2-2.1.1.jar \
  org/apache/hadoop/hadoop-client-api/3.4.2/hadoop-client-api-3.4.2.jar \
  org/apache/hadoop/hadoop-client-runtime/3.4.2/hadoop-client-runtime-3.4.2.jar ; do
  f=$(basename "$path"); [ -s "$f" ] || { echo "downloading $f"; curl -sfLO "$M/$path"; }
done
ls -1 *.jar
