#!/usr/bin/env bash
# ingest.sh: validate daily order files from a landing folder and publish them as date partitions.
#
# Usage:
#   ./ingest.sh --landing DIR --output DIR [--archive DIR] [--error DIR] [--dry-run] [--quiet]
#
# For every file named orders_YYYY-MM-DD.csv in --landing (oldest date first):
#   1. file checks : expected header, at least one data row
#   2. row checks  : 5 fields, numeric order_id and amount  → bad rows go to a rejects file
#   3. publish     : OUTPUT/clean/dt=YYYY-MM-DD/orders.csv  (written to .tmp, then mv: atomic + idempotent)
#   4. move source : → ARCHIVE/YYYY-MM-DD/ on success, → ERROR/ (+ .reason file) on failure
#
# Exit codes: 0 = all files OK (or nothing to do, or another run is active)
#             1 = at least one file failed validation
#             2 = usage / configuration error
# Portable: runs on Linux (bash 4/5, GNU tools) and macOS (bash 3.2, BSD tools).

set -euo pipefail

readonly EXPECTED_HEADER="order_id,customer_id,order_date,amount,status"
readonly FILE_PATTERN='^orders_[0-9]{4}-[0-9]{2}-[0-9]{2}\.csv$'

landing=""; output=""; archive=""; error_dir=""; dry_run=false; quiet=false

log() {
  local level="$1"; shift
  local line
  line="$(date -u '+%Y-%m-%dT%H:%M:%SZ') ${level} $*"
  if [[ -n "${log_file:-}" && "$dry_run" == false ]]; then printf '%s\n' "$line" >> "$log_file"; fi
  if [[ "$quiet" == false || "$level" != "INFO" ]]; then printf '%s\n' "$line" >&2; fi
}
die_usage() { echo "error: $*" >&2; sed -n '4,5p' "$0" >&2; exit 2; }

# ---------- arguments ----------
while [[ $# -gt 0 ]]; do
  case "$1" in
    --landing) landing="${2:-}"; shift 2 || die_usage "--landing needs a value" ;;
    --output)  output="${2:-}";  shift 2 || die_usage "--output needs a value" ;;
    --archive) archive="${2:-}"; shift 2 || die_usage "--archive needs a value" ;;
    --error)   error_dir="${2:-}"; shift 2 || die_usage "--error needs a value" ;;
    --dry-run) dry_run=true; shift ;;
    --quiet)   quiet=true; shift ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) die_usage "unknown argument: $1" ;;
  esac
done
[[ -n "$landing" ]] || die_usage "--landing is required"
[[ -n "$output"  ]] || die_usage "--output is required"
[[ -d "$landing" ]] || die_usage "landing folder not found: $landing"
archive="${archive:-$output/archive}"
error_dir="${error_dir:-$output/error}"
log_file="$output/logs/ingest.log"

if [[ "$dry_run" == false ]]; then
  mkdir -p "$output/clean" "$output/rejects" "$output/logs" "$archive" "$error_dir"
fi

# ---------- lock: never run two copies at once ----------
lock_dir="$output/.ingest.lock"
work_dir=""
if [[ "$dry_run" == false ]]; then
  if ! mkdir "$lock_dir" 2>/dev/null; then
    log WARN "another run holds $lock_dir; exiting without doing anything"
    exit 0
  fi
fi
cleanup() {
  local rc=$?
  [[ -n "$work_dir" ]] && rm -rf "$work_dir"
  [[ "$dry_run" == false ]] && rmdir "$lock_dir" 2>/dev/null
  exit "$rc"
}
trap cleanup EXIT
work_dir="$(mktemp -d)"

# ---------- helpers ----------
fail_file() {            # move a bad file to the error folder with the reason next to it
  local f="$1" reason="$2" name
  name="$(basename "$f")"
  log ERROR "$name: $reason"
  if [[ "$dry_run" == false ]]; then
    mv "$f" "$error_dir/$name"
    printf '%s\n' "$reason" > "$error_dir/$name.reason"
  fi
}

process_file() {         # returns 0 if the file was published, 1 if it failed validation
  local f="$1" name run_date header data_rows good bad clean_dir
  name="$(basename "$f")"
  run_date="${name#orders_}"; run_date="${run_date%.csv}"

  header="$(head -n 1 "$f" | tr -d '\r')"
  if [[ "$header" != "$EXPECTED_HEADER" ]]; then
    fail_file "$f" "unexpected header: [$header]"; return 1
  fi
  data_rows=$(tail -n +2 "$f" | tr -d '\r' | grep -c . || true)
  if (( data_rows == 0 )); then
    fail_file "$f" "no data rows"; return 1
  fi

  # Row-level validation in one awk pass: good rows → good.csv, bad rows → bad.csv (with a reason column)
  tail -n +2 "$f" | tr -d '\r' | grep . | awk -F, -v good="$work_dir/good.csv" -v bad="$work_dir/bad.csv" '
    NF != 5                 { print $0 ",wrong field count " NF > bad; next }
    $1 !~ /^[0-9]+$/        { print $0 ",non-numeric order_id" > bad; next }
    $4 !~ /^[0-9]+$/        { print $0 ",non-numeric amount" > bad; next }
                            { print > good }'
  good=0; bad=0
  [[ -f "$work_dir/good.csv" ]] && good=$(wc -l < "$work_dir/good.csv" | tr -d ' ')
  [[ -f "$work_dir/bad.csv"  ]] && bad=$(wc -l < "$work_dir/bad.csv" | tr -d ' ')

  if (( good == 0 )); then
    fail_file "$f" "all $bad rows are invalid"; rm -f "$work_dir"/*.csv; return 1
  fi

  log INFO "$name: rows=$data_rows good=$good rejected=$bad"
  if [[ "$dry_run" == false ]]; then
    # Note: process_file runs inside `if`, where set -e is suspended, so critical steps check themselves.
    clean_dir="$output/clean/dt=$run_date"
    mkdir -p "$clean_dir" || { log ERROR "$name: cannot create $clean_dir"; return 1; }
    { echo "$EXPECTED_HEADER"; cat "$work_dir/good.csv"; } > "$clean_dir/orders.csv.tmp" \
      || { log ERROR "$name: cannot write output"; return 1; }
    mv "$clean_dir/orders.csv.tmp" "$clean_dir/orders.csv" \
      || { log ERROR "$name: cannot publish output"; return 1; }   # atomic publish; a rerun overwrites (idempotent)
    if (( bad > 0 )); then
      mkdir -p "$output/rejects/dt=$run_date"
      { echo "$EXPECTED_HEADER,reason"; cat "$work_dir/bad.csv"; } > "$output/rejects/dt=$run_date/rejects.csv"
    else
      rm -f "$output/rejects/dt=$run_date/rejects.csv"
    fi
    mkdir -p "$archive/$run_date" && mv "$f" "$archive/$run_date/$name" \
      || { log ERROR "$name: published, but could not archive the source file"; return 1; }
  fi
  rows_loaded=$(( rows_loaded + good ))
  rows_rejected=$(( rows_rejected + bad ))
  rm -f "$work_dir"/*.csv
  return 0
}

# ---------- main ----------
processed=0; ok=0; failed=0; skipped=0; rows_loaded=0; rows_rejected=0
log INFO "run started landing=$landing output=$output dry_run=$dry_run"

# Sorted list of candidate files (ISO dates sort chronologically); bash 3.2-safe loop over find output
while IFS= read -r f; do
  name="$(basename "$f")"
  if [[ ! "$name" =~ $FILE_PATTERN ]]; then
    log WARN "skipping unexpected file: $name"; skipped=$(( skipped + 1 )); continue
  fi
  processed=$(( processed + 1 ))
  if process_file "$f"; then ok=$(( ok + 1 )); else failed=$(( failed + 1 )); fi
done < <(find "$landing" -maxdepth 1 -type f | sort)

log INFO "run finished processed=$processed ok=$ok failed=$failed skipped=$skipped rows_loaded=$rows_loaded rows_rejected=$rows_rejected"
if (( failed > 0 )); then exit 1; fi
exit 0
