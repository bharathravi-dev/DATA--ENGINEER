#!/usr/bin/env bash
# Run every lab in Chapter 38 in order. About 3-4 minutes on a 4-core laptop (Scala adds ~1 minute).
#   ./run_local.sh            small benchmark (1M and 5M rows)
#   BIG=1 ./run_local.sh      also 20M rows (needs ~8 GB free RAM, mostly for pandas)
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
fi
PY=.venv/bin/python
export PYTHONPATH=$PWD PREFECT_HOME=$PWD/.prefect DO_NOT_TRACK=1 DAGSTER_DISABLE_TELEMETRY=1
export PREFECT_SERVER_ANALYTICS_ENABLED=false PREFECT_LOGGING_LEVEL=WARNING
SIZES="1000000 5000000"; [ "${BIG:-0}" = 1 ] && SIZES="$SIZES 20000000"

echo "== 1. data";            for n in $SIZES; do $PY common/data.py --rows "$n"; done
echo "== 2. engine benchmark"; $PY engines/bench.py --rows $SIZES
echo "== 3. arrow interop";    $PY engines/arrow_interop.py
echo "== 4. scala and java"
if command -v java >/dev/null && command -v javac >/dev/null && command -v "${COURSIER:-coursier}" >/dev/null; then
  PY=../$PY bash scala/build.sh
else
  echo "   skipped: needs a JDK 17/21 and coursier (see lesson 01)"
fi
echo "== 5. compliance";       $PY compliance/lab.py
echo "== 6. orchestrators";    $PY orchestrators/dagster_assets.py 2>&1 | grep -v " - DEBUG - "; $PY orchestrators/prefect_flow.py; $PY orchestrators/sqlmesh_demo.py
echo "== 7. messy files";      $PY ingestion/make_messy_files.py; $PY ingestion/sftp_pull.py
echo "== 8. mini project";     $PY mini_project/foodrun_partner_intake.py
echo "== 9. solutions";        $PY solutions/solutions.py
echo "== 10. tests";           $PY -m pytest -q
