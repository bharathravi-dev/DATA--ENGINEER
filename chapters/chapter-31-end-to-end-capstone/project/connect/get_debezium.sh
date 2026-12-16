#!/usr/bin/env bash
# Downloads the Debezium Postgres connector from Maven Central into connect/plugins.
set -euo pipefail
cd "$(dirname "$0")"
VERSION="${DEBEZIUM_VERSION:-3.7.1.Final}"
if [ -d plugins/debezium-connector-postgres ]; then echo "debezium $VERSION already present"; exit 0; fi
mkdir -p plugins
URL="https://repo1.maven.org/maven2/io/debezium/debezium-connector-postgres/${VERSION}/debezium-connector-postgres-${VERSION}-plugin.tar.gz"
curl -sSfL "$URL" | tar xz -C plugins
echo "installed debezium-connector-postgres $VERSION"
