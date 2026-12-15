# 11: Production-Grade Bash Scripts ⭐

> The difference between a script that "works on my machine" and one you can schedule at 2 a.m. and trust: **strict mode, clear errors, logging, cleanup, locking, idempotency and options.**

## What you'll learn
- Strict mode: `set -euo pipefail`, and its gotchas
- `trap` for cleanup and error reporting
- Logging functions (timestamps, levels, stderr)
- Option parsing with `getopts`, and long options
- Safe temp files, locking (preventing double runs), retries
- Idempotent and dry-run-friendly scripts
- ShellCheck (a linter) and a reusable script template

---

## 1. ⭐ Strict mode: `set -euo pipefail`

Put this at the top of **every** script:
```bash
#!/usr/bin/env bash
set -euo pipefail
```
| Option | Effect | Without it… |
|---|---|---|
| `-e` (errexit) | Exit as soon as a command fails | The script carries on after a failure, e.g. it archives files that were never loaded |
| `-u` (nounset) | Using an unset variable is an error | A typo like `$DIRR` becomes an empty string: `rm -rf "$DIRR/"*` → disaster |
| `-o pipefail` | A pipeline fails if **any** part fails | `curl … \| jq … > out.json` "succeeds" even when curl failed |

```console
$ mkdir -p s && cat > s/no_strict.sh <<'EOF'
> #!/usr/bin/env bash
> cp missing_file.csv /tmp/ 2>/dev/null
> echo "archiving... (this should NOT run)"
> EOF
$ bash s/no_strict.sh; echo "exit=$?"
archiving... (this should NOT run)
exit=0
$ cat > s/strict.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> cp missing_file.csv /tmp/ 2>/dev/null
> echo "archiving... (this should NOT run)"
> EOF
$ bash s/strict.sh; echo "exit=$?"
exit=1
$ bash -c 'set -u; echo "dir is $TARGET_DIRR"'; echo "exit=$?"
...TARGET_DIRR: unbound variable
exit=...
```
(The script stops before running `echo`. The exit code is non-zero: 1 with bash 5 on Linux, 127 with macOS's bash 3.2.)

### Gotchas with set -e
- Commands in an `if` condition, or before `&&` / `||`, are allowed to fail without exiting (that's the point of testing them).
- `grep` returns 1 when nothing matches, so under `-e` a grep that finds nothing **stops the script**. Allow it explicitly: `count=$(grep -c ERROR log || true)`.
- `(( n++ ))` returns 1 when n was 0. Use `n=$(( n + 1 ))` under `-e`.
- With `-u`, use `"${1:-}"` to safely read an optional argument, and `"${VAR:-default}"` for optional env vars.

---

## 2. trap: always clean up

`trap 'commands' SIGNALS` runs code when the script exits or receives a signal. **EXIT** fires on any exit: success, failure or Ctrl+C.
```console
$ cat > s/trap_demo.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> tmp_dir=$(mktemp -d)
> cleanup() {
>   rc=$?
>   rm -rf "$tmp_dir"
>   echo "cleanup done (exit code $rc)"
> }
> trap cleanup EXIT
> echo "working in a temp dir"
> touch "$tmp_dir/partial_output.csv"
> false                               # simulate a failure halfway through
> echo "never printed"
> EOF
$ bash s/trap_demo.sh; echo "exit=$?"
working in a temp dir
cleanup done (exit code 1)
exit=1
```
Common uses: delete temp files, release locks, remove partial outputs, send a failure alert, and log the final status. Add `trap 'echo "failed at line $LINENO" >&2' ERR` to report **where** a failure happened.

---

## 3. Logging

```console
$ log() { printf '%s [%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" "${*:2}" >&2; }
$ log INFO "extracted 12 rows from orders.csv"
... [INFO] extracted 12 rows from orders.csv
$ log ERROR "file is empty: orders_2026-03-02.csv"
... [ERROR] file is empty: orders_2026-03-02.csv
```
- Log to **stderr** (`>&2`), so stdout stays clean for real output that might be piped.
- Include a timestamp, a level and the facts (counts, file names, durations).
- Send everything to a file as well: `exec > >(tee -a "$LOG_FILE") 2>&1` near the top of the script, or let the scheduler capture the output.
- **Never log secrets.** Avoid `set -x` (debug tracing, which prints every command and its values) in scripts that handle tokens.

---

## 4. Options with getopts

```console
$ cat > s/opts.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> usage() { echo "usage: $0 -d YYYY-MM-DD [-t table] [-n]" >&2; exit 2; }
> run_date=""; table="orders"; dry_run=false
> while getopts ":d:t:nh" opt; do
>   case "$opt" in
>     d) run_date="$OPTARG" ;;
>     t) table="$OPTARG" ;;
>     n) dry_run=true ;;
>     h) usage ;;
>     :) echo "option -$OPTARG needs a value" >&2; usage ;;
>     \?) echo "unknown option -$OPTARG" >&2; usage ;;
>   esac
> done
> shift $(( OPTIND - 1 ))
> [[ -n "$run_date" ]] || usage
> echo "run_date=$run_date table=$table dry_run=$dry_run extra_args=$#"
> EOF
$ bash s/opts.sh -d 2026-03-01
run_date=2026-03-01 table=orders dry_run=false extra_args=0
$ bash s/opts.sh -n -t customers -d 2026-03-02 extra1
run_date=2026-03-02 table=customers dry_run=true extra_args=1
$ bash s/opts.sh -t customers; echo "exit=$?"
usage: s/opts.sh -d YYYY-MM-DD [-t table] [-n]
exit=2
$ bash s/opts.sh -x -d 2026-03-01; echo "exit=$?"
unknown option -x
usage: s/opts.sh -d YYYY-MM-DD [-t table] [-n]
exit=2
```
`getopts` handles short options only. For **long options** (`--run-date 2026-03-01 --dry-run`), use a `while/case/shift` loop:
```bash
while [[ $# -gt 0 ]]; do
  case "$1" in
    --run-date) run_date="$2"; shift 2 ;;
    --run-date=*) run_date="${1#*=}"; shift ;;
    --dry-run) dry_run=true; shift ;;
    -h|--help) usage ;;
    *) echo "unknown argument: $1" >&2; usage ;;
  esac
done
```
(The mini project in file 17 uses this style.)

---

## 5. Temp files, locking, retries

### Safe temp files
```bash
tmp=$(mktemp)                  # a unique file: /tmp/tmp.XXXXXX (never hard-code /tmp/out.txt: two runs would collide)
tmp_dir=$(mktemp -d)
trap 'rm -rf "$tmp" "$tmp_dir"' EXIT
```

### Locking: prevent two copies running at once
If yesterday's run is still going when cron starts today's, two copies can process the same files twice. `mkdir` is **atomic** (it either creates the directory or fails), so it works as a lock on both Linux and macOS:
```console
$ lock_dir="/tmp/orders_ingest.lock"
$ acquire_lock() { mkdir "$lock_dir" 2>/dev/null; }
$ acquire_lock && echo "lock acquired"
lock acquired
$ acquire_lock || echo "another run is in progress, exiting"
another run is in progress, exiting
$ rmdir "$lock_dir" && echo "lock released"
lock released
```
In a script: `acquire_lock || { log WARN "already running"; exit 0; }` followed by `trap 'rmdir "$lock_dir"' EXIT`.
On Linux, `flock` is the standard tool: `exec 9>/var/lock/ingest.lock; flock -n 9 || exit 0`. Its lock is released automatically even after `kill -9`.

### Retry with backoff
```console
$ retry() {
>   local max="$1"; shift
>   local attempt=1 delay=1
>   until "$@"; do
>     if (( attempt >= max )); then echo "failed after $attempt attempts: $*" >&2; return 1; fi
>     echo "attempt $attempt failed; retrying in ${delay}s" >&2
>     sleep "$delay"; attempt=$(( attempt + 1 )); delay=$(( delay * 2 ))
>   done
> }
$ echo 0 > s/calls
$ flaky() { n=$(( $(cat s/calls) + 1 )); echo "$n" > s/calls; (( n >= 3 )); }
$ retry 5 flaky && echo "succeeded on call $(cat s/calls)"
attempt 1 failed; retrying in 1s
attempt 2 failed; retrying in 2s
succeeded on call 3
$ retry 2 false; echo "exit=$?"
attempt 1 failed; retrying in 1s
failed after 2 attempts: false
exit=1
```
`"$@"` passes the command and its arguments through intact: `retry 5 aws s3 cp "$f" "s3://bucket/landing/"`. `curl` also has built-in retries: `curl --retry 5 --retry-delay 2 --fail …`.

---

## 6. Idempotency & dry runs

**Idempotent** = running it twice gives the same result as running it once (the same idea as Chapters 1 and 2):
| Not idempotent ❌ | Idempotent ✅ |
|---|---|
| `mkdir out` (fails on the second run) | `mkdir -p out` |
| `cat new.csv >> all.csv` (duplicates on rerun) | Write `out/dt=$run_date/part.csv` (overwrite that date's partition) |
| `rm landing/*` before processing | Process, then **move** each file to `archive/` |
| `cp` that half-completes | Write to `.tmp`, then `mv` (atomic) |
| A counter that's incremented every run | Recompute it from the source |

**Dry-run flag:** print what would happen without doing it:
```bash
run() { if [[ "$dry_run" == true ]]; then echo "DRY-RUN: $*"; else "$@"; fi; }
run mv "$f" "$archive_dir/"
run aws s3 cp "$f" "s3://bucket/landing/"
```

---

## 7. ShellCheck: lint your scripts

ShellCheck (`brew install shellcheck` / `apt install shellcheck`, or the VS Code extension) finds bugs **before** you run the script: unquoted variables, useless `cat`, `[ ]` mistakes, unreachable code…
```bash
$ shellcheck ingest.sh
In ingest.sh line 12:
rm -rf $target_dir/*
       ^---------^ SC2086: Double quote to prevent globbing and word splitting.
```
Run it in CI alongside your Python linters (Chapter 2, file 16).

---

## 8. A reusable script template

```bash
#!/usr/bin/env bash
# Description: what this script does, its inputs and outputs, and an example call.
# Usage: ./script.sh --run-date YYYY-MM-DD [--dry-run]
set -euo pipefail
IFS=$'\n\t'                                   # safer word splitting (newline/tab only)

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # works from any cwd (and in cron)
readonly LOG_PREFIX="$(basename "$0")"

log()  { printf '%s %-5s %s: %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$1" "$LOG_PREFIX" "${*:2}" >&2; }
die()  { log ERROR "$*"; exit 1; }
usage(){ sed -n '2,3p' "$0" >&2; exit 2; }

run_date=""; dry_run=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --run-date) run_date="${2:?--run-date needs a value}"; shift 2 ;;
    --dry-run)  dry_run=true; shift ;;
    -h|--help)  usage ;;
    *)          log ERROR "unknown argument: $1"; usage ;;
  esac
done
[[ "$run_date" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || die "invalid or missing --run-date"

lock_dir="/tmp/${LOG_PREFIX}.lock"
mkdir "$lock_dir" 2>/dev/null || { log WARN "already running; exiting"; exit 0; }
tmp_dir="$(mktemp -d)"
cleanup() { rc=$?; rm -rf "$tmp_dir"; rmdir "$lock_dir" 2>/dev/null || true; log INFO "finished rc=$rc"; }
trap cleanup EXIT

main() {
  log INFO "start run_date=$run_date dry_run=$dry_run"
  # … the real work: small functions called from here …
}
main "$@"
```

---

## Clean up
```console
$ rm -r s
```

---

## Common mistakes
1. No `set -euo pipefail`
2. `set -e` surprises (`grep` finding nothing, `(( x++ ))`)
3. No cleanup on failure (partial files and stale locks left behind)
4. Hard-coded `/tmp/file` names (concurrent runs collide; use `mktemp`)
5. Relative paths that break under cron (use `SCRIPT_DIR`)
6. No locking, so overlapping runs double-process files
7. Logging to stdout and polluting piped output, or logging secrets
8. Never running ShellCheck

## Interview questions
1. What does `set -euo pipefail` do? Explain each part.
2. How do you make sure temp files are removed even if the script fails?
3. How would you prevent two instances of a cron job running at once?
4. How do you parse command-line options in bash?
5. What makes a shell script idempotent?
6. How do you retry a flaky command with backoff?
7. How do you find the directory a script lives in?
8. What is ShellCheck?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#11-bash-scripting-production))
1. Take `rowcount.sh` from file 10 and add strict mode, a `log` function and a `-q` (quiet) option with getopts.
2. Write a script that creates a temp dir, writes a file into it, and always deletes the dir on exit. Prove it by making the script fail on purpose.
3. Add a `mkdir` lock to a script that sleeps for 10 seconds, start it twice in two terminals, and observe the second one exiting.
4. Write `run()` with a `--dry-run` flag and use it to "move" every landing CSV to `archive/` (printing, not moving).
5. Why does this script exit early under `set -e`, and how do you fix it? `errors=$(grep -c ERROR app.log); echo "errors: $errors"` (when app.log has no ERROR lines)

**Next:** [12-scheduling-with-cron.md](12-scheduling-with-cron.md)
