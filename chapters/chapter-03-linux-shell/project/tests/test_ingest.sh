#!/usr/bin/env bash
# Tests for ingest.sh. Plain bash, no framework needed:  bash tests/test_ingest.sh
# Every test builds its own temporary workspace, so the practice data is never modified.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$HERE/../ingest.sh"
LANDING_SRC="$HERE/../../practice-data/landing"
pass=0; fail=0; ws=""

check() {                 # check "description" command args…
  local desc="$1"; shift
  if "$@"; then pass=$(( pass + 1 )); echo "  ok   - $desc"
  else fail=$(( fail + 1 )); echo "  FAIL - $desc"; fi
}
new_ws() {                # a fresh workspace with a copy of the 5 landing files
  ws="$(mktemp -d)"; mkdir -p "$ws/landing"; cp "$LANDING_SRC"/* "$ws/landing/"
}
run() {                   # run the script against the workspace; the exit code is saved in $rc
  bash "$SCRIPT" --landing "$ws/landing" --output "$ws/out" --quiet "$@" 2> "$ws/stderr"; rc=$?
}
lines() { wc -l < "$1" | tr -d ' '; }
count_files() {           # count_files DIR [NAME_PATTERN]
  if [[ $# -ge 2 ]]; then find "$1" -type f -name "$2" | wc -l | tr -d ' '
  else find "$1" -type f | wc -l | tr -d ' '; fi
}
contains() { grep -q -- "$2" "$1"; }
equals() { [[ "$1" == "$2" ]]; }

echo "# 1. first run on the practice landing files"
new_ws; run
check "exit code is 1 (two files failed)"                    equals "$rc" 1
check "03-01 published with header + 4 good rows"            equals "$(lines "$ws/out/clean/dt=2026-03-01/orders.csv")" 5
check "03-04 published with header + 3 rows"                 equals "$(lines "$ws/out/clean/dt=2026-03-04/orders.csv")" 4
check "03-01 bad row written to rejects with a reason"       contains "$ws/out/rejects/dt=2026-03-01/rejects.csv" "non-numeric amount"
check "empty file moved to error/"                           test -f "$ws/out/error/orders_2026-03-02.csv"
check "empty file has a reason"                              contains "$ws/out/error/orders_2026-03-02.csv.reason" "no data rows"
check "schema-drift file moved to error/ with a reason"      contains "$ws/out/error/orders_2026-03-03.csv.reason" "unexpected header"
check "good files archived by date"                          equals "$(count_files "$ws/out/archive" "orders_*.csv")" 2
check "only README.txt left in landing"                      equals "$(ls "$ws/landing")" "README.txt"
check "summary line in the log"                              contains "$ws/out/logs/ingest.log" "processed=4 ok=2 failed=2 skipped=1 rows_loaded=7 rows_rejected=1"
check "lock released after the run"                          test ! -d "$ws/out/.ingest.lock"

echo "# 2. rerun with nothing new (idempotent, no-op)"
run
check "exit code is 0"                                       equals "$rc" 0
check "nothing processed"                                    contains "$ws/out/logs/ingest.log" "processed=0 ok=0 failed=0"

echo "# 3. the same file delivered again (overwrites its partition, no duplicates)"
cp "$LANDING_SRC/orders_2026-03-04.csv" "$ws/landing/"
run
check "exit code is 0"                                       equals "$rc" 0
check "03-04 partition still has exactly 3 rows"             equals "$(lines "$ws/out/clean/dt=2026-03-04/orders.csv")" 4
rm -rf "$ws"

echo "# 4. dry run changes nothing"
new_ws; run --dry-run
check "dry run still reports the failures (exit 1)"          equals "$rc" 1
check "landing untouched (5 files)"                          equals "$(count_files "$ws/landing")" 5
check "no output folder created"                             test ! -d "$ws/out"
rm -rf "$ws"

echo "# 5. a second copy exits when the lock is held"
new_ws; mkdir -p "$ws/out/.ingest.lock"; run
check "exit code is 0 (skip, not an error)"                  equals "$rc" 0
check "warning explains why"                                 contains "$ws/stderr" "another run holds"
check "landing untouched"                                    equals "$(count_files "$ws/landing")" 5
rm -rf "$ws"

echo "# 6. usage errors"
new_ws
bash "$SCRIPT" --landing "$ws/landing" 2>/dev/null; rc=$?
check "missing --output → exit 2"                            equals "$rc" 2
bash "$SCRIPT" --landing "$ws/landing" --output "$ws/out" --bogus 2>/dev/null; rc=$?
check "unknown argument → exit 2"                            equals "$rc" 2
bash "$SCRIPT" --landing "$ws/nope" --output "$ws/out" 2>/dev/null; rc=$?
check "missing landing folder → exit 2"                      equals "$rc" 2
rm -rf "$ws"

echo "# 7. Windows (CRLF) line endings are handled"
ws="$(mktemp -d)"; mkdir -p "$ws/landing"
printf 'order_id,customer_id,order_date,amount,status\r\n11,1,2026-03-05,500,DELIVERED\r\n' > "$ws/landing/orders_2026-03-05.csv"
run
check "exit code is 0"                                       equals "$rc" 0
check "published file has no carriage returns"               test "$(grep -c $'\r' "$ws/out/clean/dt=2026-03-05/orders.csv")" -eq 0
rm -rf "$ws"

echo "# 8. a file where every row is invalid"
ws="$(mktemp -d)"; mkdir -p "$ws/landing"
printf 'order_id,customer_id,order_date,amount,status\nx,1,2026-03-06,10,DELIVERED\n12,1,2026-03-06,abc,DELIVERED\n' > "$ws/landing/orders_2026-03-06.csv"
run
check "exit code is 1"                                       equals "$rc" 1
check "reason says all rows are invalid"                     contains "$ws/out/error/orders_2026-03-06.csv.reason" "all 2 rows are invalid"
rm -rf "$ws"

echo
echo "passed: $pass  failed: $fail"
(( fail == 0 ))
