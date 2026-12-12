#!/usr/bin/env bash
# run_all.sh: build the Chapter 4 warehouse end to end in PostgreSQL.
#
# Usage:  ./run_all.sh [extra psql connection options]
#   e.g.  ./run_all.sh -d dw_practice
#         ./run_all.sh -h localhost -p 5432 -U postgres -d dw_practice
# Steps: load the Chapter 1 OLTP source → create the dw schema → three incremental loads
#        (as of 2026-01-31, 2026-02-15, 2026-03-31) → rerun the last load (idempotency) → tests → reports.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_SQL="$HERE/../../chapter-01-sql/sample-data/postgresql.sql"
PSQL=(psql -X -q -v ON_ERROR_STOP=1 "$@")
export PGOPTIONS="${PGOPTIONS:-} -c client_min_messages=warning"     # hide "does not exist, skipping" notices

log() { printf '\n### %s\n' "$*"; }

log "1. load the OLTP source (Chapter 1 practice data)"
"${PSQL[@]}" -f "$SOURCE_SQL" > /dev/null

log "2. create the warehouse schema"
"${PSQL[@]}" -f "$HERE/sql/01_schema.sql"

load() {
  local d="$1"
  log "load as of $d"
  for f in 02_load_dim_date 03_load_dim_product 04_load_dim_customer_scd2 05_load_fact_sales; do
    "${PSQL[@]}" -v load_date="$d" -f "$HERE/sql/$f.sql"
  done
  "${PSQL[@]}" -At -c "SELECT 'customer versions: ' || COUNT(*) FILTER (WHERE customer_key > 0)
                        || ', fact rows: ' || (SELECT COUNT(*) FROM dw.fact_sales) FROM dw.dim_customer"
}

load 2026-01-31      # initial load: before any customer changes
load 2026-02-15      # customer 3 → Madurai, customer 1 → Mysore, new customer 4
load 2026-03-31      # customer 3 → Coimbatore, new customer 5
log "rerun the last load (must change nothing)"
load 2026-03-31

log "3. model tests"
"${PSQL[@]}" -f "$HERE/sql/06_tests.sql"

log "4. reports"
"${PSQL[@]}" -f "$HERE/sql/07_reports.sql"
