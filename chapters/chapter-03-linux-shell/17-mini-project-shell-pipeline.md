# 17: Mini Project: A Production-Style File Ingestion Script ⭐

> Everything from this chapter in one real script: file operations, text processing (`awk`, `grep`), strict mode, `trap`, locking, logging, options, exit codes, idempotency, cron, and tests.
> Code: [project/ingest.sh](project/ingest.sh) · Tests: [project/tests/test_ingest.sh](project/tests/test_ingest.sh) · It runs on **Linux (bash 5)** and **macOS (bash 3.2)**.

---

## 1. The problem

A source system drops one CSV per day into a **landing** folder: `orders_YYYY-MM-DD.csv`. Sometimes it sends junk:
| File in `practice-data/landing/` | Problem |
|---|---|
| `orders_2026-03-01.csv` | One row has the amount `12a` |
| `orders_2026-03-02.csv` | Header only: no data |
| `orders_2026-03-03.csv` | **Schema drift**: an extra `channel` column |
| `orders_2026-03-04.csv` | Clean |
| `README.txt` | Not a data file at all |

**Requirements:**
1. Process only files matching the naming pattern, oldest date first; skip anything else with a warning.
2. **File-level checks:** exact expected header, at least one data row. On failure, move the file to `error/` with a `.reason` file.
3. **Row-level checks:** 5 fields, numeric `order_id` and `amount`. Bad rows go to a rejects file, and good rows are still published.
4. **Publish** good rows to `clean/dt=YYYY-MM-DD/orders.csv` (a date partition: Spark, Hive and Auto Loader understand this layout), **atomically**.
5. **Archive** successfully processed source files by date.
6. **Idempotent:** rerunning does nothing new; a re-delivered file overwrites its partition (no duplicates).
7. **Safe to schedule:** a lock prevents overlapping runs, logs have timestamps, the exit code is non-zero when something failed, and `--dry-run` is available.

---

## 2. Run it

```bash
cd chapters/chapter-03-linux-shell
mkdir -p /tmp/ingest-demo/landing && cp practice-data/landing/* /tmp/ingest-demo/landing/
cd /tmp/ingest-demo && /path/to/chapter-03-linux-shell/project/ingest.sh --landing landing --output out; echo "exit=$?"
```
(The script **moves** files out of the landing folder, so always point it at a **copy**, never at `practice-data/landing` itself.)

**Actual output:**
```text
2026-11-29T17:18:18Z INFO run started landing=landing output=out dry_run=false
2026-11-29T17:18:18Z WARN skipping unexpected file: README.txt
2026-11-29T17:18:19Z INFO orders_2026-03-01.csv: rows=5 good=4 rejected=1
2026-11-29T17:18:19Z ERROR orders_2026-03-02.csv: no data rows
2026-11-29T17:18:19Z ERROR orders_2026-03-03.csv: unexpected header: [order_id,customer_id,order_date,amount,status,channel]
2026-11-29T17:18:19Z INFO orders_2026-03-04.csv: rows=3 good=3 rejected=0
2026-11-29T17:18:19Z INFO run finished processed=4 ok=2 failed=2 skipped=1 rows_loaded=7 rows_rejected=1
exit=1
```
**What it produced:**
```text
out/
├── archive/2026-03-01/orders_2026-03-01.csv      ← processed sources, kept for audit and reprocessing
├── archive/2026-03-04/orders_2026-03-04.csv
├── clean/dt=2026-03-01/orders.csv                ← published partitions (header + good rows)
├── clean/dt=2026-03-04/orders.csv
├── error/orders_2026-03-02.csv  (+ .reason: "no data rows")
├── error/orders_2026-03-03.csv  (+ .reason: "unexpected header: [...,channel]")
├── logs/ingest.log
└── rejects/dt=2026-03-01/rejects.csv             ← 4,3,2026-03-01,12a,DELIVERED,non-numeric amount
```
**Run it again:** nothing left to process, so the exit code is 0:
```text
2026-11-29T17:18:19Z INFO run finished processed=0 ok=0 failed=0 skipped=1 rows_loaded=0 rows_rejected=0
```

### Options and exit codes
| Option | Meaning |
|---|---|
| `--landing DIR` | **Required.** Where the files arrive |
| `--output DIR` | **Required.** Root for clean/, rejects/, archive/, error/, logs/ |
| `--archive DIR`, `--error DIR` | Override the default `OUTPUT/archive`, `OUTPUT/error` |
| `--dry-run` | Validate and report only: nothing is written or moved |
| `--quiet` | Only WARN/ERROR lines on stderr (the log file still gets everything) |

| Exit code | Meaning | What a scheduler should do |
|---|---|---|
| 0 | All files OK, nothing to do, or another run is active | Nothing |
| 1 | At least one file failed validation | **Alert** someone to look in `error/` |
| 2 | Usage / configuration error | Alert: the job definition is wrong |

---

## 3. Code walkthrough: the key ideas

### 3.1 Strict mode, cleanup and a lock (file 11)
```bash
set -euo pipefail
...
if ! mkdir "$lock_dir" 2>/dev/null; then
  log WARN "another run holds $lock_dir; exiting without doing anything"
  exit 0
fi
cleanup() { local rc=$?; [[ -n "$work_dir" ]] && rm -rf "$work_dir"; [[ "$dry_run" == false ]] && rmdir "$lock_dir" 2>/dev/null; exit "$rc"; }
trap cleanup EXIT
```
`mkdir` is atomic, so it works as a portable lock. The `trap` always removes the temp dir and releases the lock, whether the run succeeds, fails or is interrupted. (On Linux only, `flock` would also survive `kill -9`.)

### 3.2 Choosing files safely (files 02, 05, 10)
```bash
while IFS= read -r f; do
  name="$(basename "$f")"
  [[ "$name" =~ $FILE_PATTERN ]] || { log WARN "skipping unexpected file: $name"; continue; }
  ...
done < <(find "$landing" -maxdepth 1 -type f | sort)
```
ISO dates in file names sort chronologically, so `sort` gives the oldest first. `done < <(…)` (process substitution) keeps the counters in the current shell. A `find | while` pipe would run the loop in a subshell, and the counters would be lost.

### 3.3 Validation in one awk pass (file 05)
```bash
tail -n +2 "$f" | tr -d '\r' | grep . | awk -F, -v good="$work_dir/good.csv" -v bad="$work_dir/bad.csv" '
  NF != 5          { print $0 ",wrong field count " NF > bad; next }
  $1 !~ /^[0-9]+$/ { print $0 ",non-numeric order_id" > bad; next }
  $4 !~ /^[0-9]+$/ { print $0 ",non-numeric amount" > bad; next }
                   { print > good }'
```
It skips the header, strips Windows `\r`, drops blank lines, then routes each row to good or bad (with a reason). This is the same **quarantine pattern** as the Python ETL in Chapter 2, done in a single streaming pass.

### 3.4 Atomic, idempotent publish (files 03, 11)
```bash
{ echo "$EXPECTED_HEADER"; cat "$work_dir/good.csv"; } > "$clean_dir/orders.csv.tmp"
mv "$clean_dir/orders.csv.tmp" "$clean_dir/orders.csv"
```
Readers never see a half-written file (`mv` is atomic). Because each date has exactly one output file that is **overwritten**, a re-delivered file can't create duplicates: the same idea as `INSERT OVERWRITE … PARTITION` and Delta `REPLACE WHERE` (Chapter 1).

### 3.5 A set -e gotcha, handled
`process_file` is called inside `if process_file "$f"; then`, and **inside an `if` condition, `set -e` is suspended**, so a failing `mv` wouldn't stop the function. The publish and archive steps therefore check themselves:
```bash
mv "$clean_dir/orders.csv.tmp" "$clean_dir/orders.csv" || { log ERROR "$name: cannot publish output"; return 1; }
```

### 3.6 Portability choices (file 01)
| Avoided (non-portable) | Used instead |
|---|---|
| `flock` (Linux only) | A `mkdir` lock |
| `sed -i` (different on GNU and BSD) | Write a new file, then `mv` |
| `mapfile`, `declare -A`, `${var,,}` (bash 4+) | A `while read` loop, plain variables |
| `date -d` (GNU only) | Dates parsed from the file names; `date -u +FORMAT` only |
| `grep -P` | `[[ =~ ]]` and awk regex |

---

## 4. Tests

```bash
bash project/tests/test_ingest.sh
```
```text
# 1. first run on the practice landing files
  ok   - exit code is 1 (two files failed)
  ok   - 03-01 published with header + 4 good rows
  ...
# 8. a file where every row is invalid
  ok   - exit code is 1
  ok   - reason says all rows are invalid

passed: 28  failed: 0
```
| Test group | Proves |
|---|---|
| 1. First run | Publishing, rejects, error routing with reasons, archiving, the summary line, the lock is released |
| 2. Rerun | Nothing to do → exit 0 (idempotent) |
| 3. Re-delivered file | The partition is overwritten, not duplicated |
| 4. `--dry-run` | Nothing is moved or written, but failures are still reported |
| 5. Lock held | A second copy exits cleanly without touching anything |
| 6. Usage errors | Exit code 2 for missing or unknown arguments |
| 7. CRLF input | Windows line endings are cleaned |
| 8. All rows invalid | The file goes to error/ with a clear reason |

Each test builds its own temp workspace (`mktemp -d`), so the practice data is never modified. In a real repo, you'd also run **ShellCheck** in CI (`shellcheck project/*.sh`). For bigger shell test suites, look at the `bats` framework.

---

## 5. Schedule it

```bash
# crontab -e   (see file 12)
SHELL=/bin/bash
PATH=/usr/local/bin:/usr/bin:/bin
MAILTO=data-alerts@example.com
# every 15 minutes; the script's own lock prevents overlap; all output goes to a log
*/15 * * * * /opt/etl/ingest.sh --landing /data/landing/orders --output /data/lake/orders --quiet >> /var/log/etl/ingest_cron.log 2>&1
```
With an orchestrator instead (Airflow, Phase 3 of the course):
```python
BashOperator(task_id="ingest_orders",
             bash_command="/opt/etl/ingest.sh --landing /data/landing/orders --output /data/lake/orders --quiet")
# a non-zero exit code → the task fails → Airflow retries and alerts
```

---

## 6. Extend it (portfolio ideas)

| Level | Extension |
|---|---|
| ⭐ | Add a `--max-reject-rate` option: fail the file when more than N% of its rows are rejected |
| ⭐ | Write a `_SUCCESS` marker file in each published partition |
| ⭐⭐ | Track processed files and checksums in `processed.log`, and refuse to reprocess an identical file |
| ⭐⭐ | Upload the published partitions to S3/ADLS/GCS with `aws s3 cp` / `azcopy` / `gcloud storage cp` (file 15), with a retry function |
| ⭐⭐ | Send a Slack/Teams webhook message (with `curl`) when the exit code is 1 |
| ⭐⭐⭐ | Load the clean partitions into PostgreSQL with `psql \copy` (Chapter 1), idempotently: delete the partition's rows, then copy, inside one transaction |
| ⭐⭐⭐ | Run it in Docker on a schedule (Dockerfile in file 15) and add GitHub Actions CI with ShellCheck plus the test suite |
| ⭐⭐⭐ | Rewrite the validation step in Python (Chapter 2's ETL project) and compare: when is bash the better tool, and when is Python? |

---

## 7. How to talk about it in an interview

> "I wrote a bash ingestion script that validates daily landing files at two levels: file level (header and emptiness checks, with bad files routed to an error folder with a reason) and row level (awk splits good rows from rejects). It publishes date partitions atomically with temp-file-plus-mv, so reruns and re-deliveries are idempotent. It uses strict mode, a trap for cleanup, a mkdir lock to prevent overlapping cron runs, timestamped logs and meaningful exit codes, so the scheduler alerts on failures. I kept it portable between GNU and BSD tools and covered it with a 28-check test script."

**Follow-ups to prepare for:** "Why not Python?" (bash is fine for orchestration and simple checks; the moment logic grows, move it to Python) · "How would this work on S3?" (S3 events → Lambda, or Auto Loader; there's no `mv` on object storage, so copy then delete, and make it idempotent) · "What if two servers run it?" (a `mkdir` lock is per machine; use a distributed lock, or a single scheduler).

**Next:** [18-exercises.md](18-exercises.md)
