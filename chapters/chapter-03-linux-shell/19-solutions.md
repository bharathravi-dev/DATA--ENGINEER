# 19: Solutions

> ⚠️ Try first, then compare. In the shell there are many correct answers; if yours gives the same result and is readable, it's correct.
> Run from the `chapter-03-linux-shell/` folder. Solutions in `console` blocks were run and checked. Scripts are created in a scratch folder `sol/`, which is deleted at the end.

**Contents:** [Try-it-yourself solutions (files 01–16)](#try-it-yourself-solutions) · [Exercise solutions](#exercise-solutions)

---

# Try-it-yourself solutions

## 01 Why Linux and Setup
1. `echo "$SHELL"` shows your login shell (e.g. `/bin/zsh`); `bash --version` shows bash's version (3.2 on a stock Mac, 5.x on Linux).
2. `type echo pwd python3 ll` → `echo` and `pwd` are shell builtins, `python3` is a file on your PATH, and `ll` is an alias (if your shell config defines it) or "not found".
3. In `man sort`: `-n` sorts numerically, `-r` reverses the order (search inside `man` with `/numeric`).
4. Press `Ctrl+R`, type part of the command, press `Ctrl+R` again to cycle through older matches, and `Enter` to run it.

## 02 Filesystem and Navigation
```console
$ printf 'orders_2026-03-%02d.csv\n' $(seq 1 7) | head -3
orders_2026-03-01.csv
orders_2026-03-02.csv
orders_2026-03-03.csv
$ ls practice-data/landing/orders_2026-03-0[2-4].csv
practice-data/landing/orders_2026-03-02.csv
practice-data/landing/orders_2026-03-03.csv
practice-data/landing/orders_2026-03-04.csv
```
1. `ls -t practice-data/landing/*.csv` (newest first; add `-l` for details).
2. In zsh or bash 4+: `echo orders_2026-03-{01..07}.csv`. The portable version is the `printf` + `seq` command above.
4. `cd -` returns to the previous directory (and prints it); `cd` with no argument goes to your home directory.

## 03 File Operations
```console
$ mkdir -p sol && cd sol
$ mkdir -p lake/bronze/orders/dt=2026-03-0{1,2,3} && ls lake/bronze/orders
dt=2026-03-01
dt=2026-03-02
dt=2026-03-03
$ mkdir -p work/process work/archive/2026-03
$ cp ../practice-data/landing/orders_2026-03-0[34].csv work/process/ && mv work/process/* work/archive/2026-03/ && ls work/archive/2026-03
orders_2026-03-03.csv
orders_2026-03-04.csv
$ cd ..
$ find practice-data -type f -size -200c | wc -l
7
$ find practice-data/landing -name "*.csv" -exec head -n 1 {} \; | sort | uniq -c
3 order_id,customer_id,order_date,amount,status
1 order_id,customer_id,order_date,amount,status,channel
```
5. Preview first: `find /data/tmp -name "*.tmp" -mtime +2 -print`. Only once the list looks right: `find /data/tmp -name "*.tmp" -mtime +2 -delete`.

## 04 Viewing Files
```console
$ head -n 1 practice-data/landing/*.csv
==> practice-data/landing/orders_2026-03-01.csv <==
order_id,customer_id,order_date,amount,status

==> practice-data/landing/orders_2026-03-02.csv <==
order_id,customer_id,order_date,amount,status

==> practice-data/landing/orders_2026-03-03.csv <==
order_id,customer_id,order_date,amount,status,channel

==> practice-data/landing/orders_2026-03-04.csv <==
order_id,customer_id,order_date,amount,status
$ sed -n '3,5p' practice-data/app.log
2026-03-01 09:00:02 WARNING [orders_etl] bad amount order_id=11 value=12a
2026-03-01 09:00:02 WARNING [orders_etl] bad date order_id=10 value=25/03/2026
2026-03-01 09:00:03 ERROR [orders_etl] db connection failed attempt=1
$ echo $(( $(wc -l < practice-data/landing/orders_2026-03-04.csv) - 1 ))
3
$ printf 'id,name\r\n1,Anil\r\n' > sol/crlf.csv && cat -v sol/crlf.csv
id,name^M
1,Anil^M
$ tr -d '\r' < sol/crlf.csv > sol/lf.csv && cat -v sol/lf.csv
id,name
1,Anil
$ comm -23 <(tail -n +2 practice-data/landing/orders_2026-03-01.csv | cut -d, -f1 | sort) <(tail -n +2 practice-data/landing/orders_2026-03-04.csv | cut -d, -f1 | sort)
1
2
3
4
5
```

## 05 Text Processing
```console
$ awk '{print $6}' practice-data/access.log | tr -d '"' | sort | uniq -c | sort -rn
17 GET
1 PUT
1 POST
1 DELETE
$ awk '$9 ~ /^4/ {print $1}' practice-data/access.log | sort -u
10.0.0.5
192.168.1.12
192.168.1.13
$ awk '{bytes[$1] += $10} END {for (ip in bytes) print bytes[ip], ip}' practice-data/access.log | sort -rn
2610 10.0.0.5
1218 192.168.1.10
896 192.168.1.11
800 192.168.1.14
364 192.168.1.12
32 192.168.1.15
32 192.168.1.13
$ grep -o '\[[a-z_]*\]' practice-data/app.log | sort | uniq -c
5 [customers_etl]
11 [orders_etl]
$ awk -F, 'NR > 1 {print $1 "|" $2 "|" toupper($3) "|" $4}' practice-data/products.csv
1|Laptop|ELECTRONICS|60000
2|Mouse|ELECTRONICS|800
3|Desk|FURNITURE|12000
4|Chair|FURNITURE|7000
$ jq -r '.[] | select((.tags // []) | index("premium")) | [.name, .address.city] | @csv' practice-data/customers.json
"Anil","Bangalore"
"Bhavna","Mumbai"
$ sort -k11,11nr practice-data/access.log | head -1 | awk '{print $11, $7}'
3.100 /api/orders
```

## 06 Pipes and Redirection
```console
$ ls practice-data/orders.csv practice-data/missing.csv > sol/found.txt 2> sol/missing.txt; cat sol/found.txt
practice-data/orders.csv
$ cat sol/missing.txt
ls: ...missing.csv...No such file or directory
$ n=$(grep -c ERROR practice-data/app.log || true); if (( n == 0 )); then echo "OK"; else echo "FAILED ($n errors)"; fi
FAILED (3 errors)
$ false | true; echo "without pipefail: $?"
without pipefail: 0
$ (set -o pipefail; false | true; echo "with pipefail: $?")
with pipefail: 1
$ run_date=2026-03-01
$ cat > sol/job.yaml <<EOF
> env: dev
> bucket: s3://lake-dev
> run_date: ${run_date}
> EOF
$ cat sol/job.yaml
env: dev
bucket: s3://lake-dev
run_date: 2026-03-01
$ comm -23 <(tail -n +2 practice-data/customers.csv | cut -d, -f1 | sort -u) <(tail -n +2 practice-data/orders.csv | cut -d, -f2 | sort -u)
$ comm -13 <(tail -n +2 practice-data/customers.csv | cut -d, -f1 | sort -u) <(tail -n +2 practice-data/orders.csv | cut -d, -f2 | sort -u)
9
```
5. The first `comm` prints nothing: every customer has at least one order. The reverse check (`-13`) is more interesting: customer id **9** appears in orders but not in customers, an orphan record (a referential-integrity problem).

## 07 Permissions and Users
1. `rwxr-x---` = **750**, `rw-rw-r--` = **664**, `r--------` = **400**.
2. `750` = `rwxr-x---`, `640` = `rw-r-----`, `711` = `rwx--x--x`.
```console
$ printf '#!/usr/bin/env bash\ndate +%%Y\n' > sol/today.sh && chmod 700 sol/today.sh && ls -l sol/today.sh | cut -c1-10
-rwx------
$ ./sol/today.sh | grep -Ec '^[0-9]{4}$'
1
```
4. You also need **execute (`x`) permission on every directory in the path** (`/data` and `/data/team`). Without `x` on a directory you can't reach anything inside it, whatever the file's own permissions are.
5. `sudo chgrp -R data_eng /data/team && sudo chmod -R g+rX /data/team`. Capital `X` adds execute only to directories (and to files that are already executable), so data files don't become executable.

## 08 Processes and Jobs
1.
```bash
sleep 300 &
pgrep -f "sleep 300"          # or: echo $!
kill "$(pgrep -f 'sleep 300')"   # SIGTERM (graceful)
```
```console
$ start=$(date +%s); sleep 3 & sleep 2 & sleep 1 & wait; echo "done after $(( $(date +%s) - start ))s"
done after ...s
```
2. About **3 seconds** (the longest job), not 6, because they ran in parallel.
3. Linux: `ps aux --sort=-%mem | head -6`. macOS: `ps aux -m | head -6`.
4. `sudo lsof -i :5432`, or on Linux `sudo ss -ltnp 'sport = :5432'`.
5. `nohup` makes the process ignore SIGHUP (the hang-up signal sent when your terminal or SSH session closes), and its output goes to a file instead of the terminal, so it keeps running after you log out. (Use `tmux` if you want to reattach to it interactively later.)

## 09 Environment and Shell Config
```console
$ X=1; bash -c 'echo "child: [$X]"'
child: []
$ export X; bash -c 'echo "child: [$X]"'
child: [1]
$ logerr() { grep -c ERROR "$1"; }
$ logerr practice-data/app.log
3
$ printf 'ENV=dev\nBATCH_SIZE=500\n' > sol/demo.env
$ set -a; source sol/demo.env; set +a; echo "$ENV $BATCH_SIZE"
dev 500
```
2. `echo "$PATH" | tr ':' '\n' | nl` (or `| awk '{print NR": "$0}'`).
3. An alias is a plain text substitution, and it can't put an argument in the middle of a command. A function receives arguments as `$1`, so use a function, as above.

## 10 Bash Scripting Basics
```console
$ cat > sol/rowcount.sh <<'EOF'
> #!/usr/bin/env bash
> status=0
> for f in "$@"; do
>   if [[ -f "$f" ]]; then
>     echo "$(basename "$f"): $(( $(wc -l < "$f") - 1 )) rows"
>   else
>     echo "rowcount: $f: no such file" >&2
>     status=1
>   fi
> done
> exit "$status"
> EOF
$ bash sol/rowcount.sh practice-data/products.csv practice-data/nope.csv practice-data/customers.csv; echo "exit=$?"
products.csv: 4 rows
rowcount: practice-data/nope.csv: no such file
customers.csv: 5 rows
exit=1
$ f=practice-data/landing/orders_2026-03-04.csv; b="${f##*/}"; d="${b#orders_}"; echo "${d%.csv}"
2026-03-04
$ require_file() { [[ -s "$1" ]] || { echo "required file missing or empty: $1" >&2; exit 3; }; }
$ (require_file practice-data/nope.csv); echo "exit=$?"
required file missing or empty: practice-data/nope.csv
exit=3
$ while IFS=, read -r id name city; do [[ "$id" == customer_id ]] && continue; echo "$name ($city)"; done < practice-data/customers.csv
Anil (Bangalore)
Bhavna (Mumbai)
Chetan (Chennai)
Deepa (Hyderabad)
Farhan (Pune)
$ bucket_for() {
>   case "$1" in
>     dev|test|prod) echo "s3://lake-$1" ;;
>     *) echo "unknown environment: $1" >&2; return 1 ;;
>   esac
> }
$ bucket_for prod
s3://lake-prod
$ bucket_for staging; echo "exit=$?"
unknown environment: staging
exit=1
```
(The `(require_file …)` parentheses run it in a subshell, so its `exit 3` doesn't close your terminal. In a script, `exit` is exactly what you want.)

## 11 Bash Scripting Production
```console
$ cat > sol/rowcount2.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> quiet=false
> log() { [[ "$quiet" == true ]] || echo "[$(date +%H:%M:%S)] $*" >&2; }
> while getopts ":q" opt; do
>   case "$opt" in q) quiet=true ;; \?) echo "unknown option -$OPTARG" >&2; exit 2 ;; esac
> done
> shift $(( OPTIND - 1 ))
> for f in "$@"; do
>   log "counting $f"
>   echo "$(basename "$f"): $(( $(wc -l < "$f") - 1 ))"
> done
> EOF
$ bash sol/rowcount2.sh -q practice-data/products.csv
products.csv: 4
$ bash sol/rowcount2.sh practice-data/products.csv
[...] counting practice-data/products.csv
products.csv: 4
$ cat > sol/tmpdemo.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> tmp=$(mktemp -d)
> echo "$tmp" > sol/last_tmp_path
> trap 'rm -rf "$tmp"' EXIT
> echo data > "$tmp/out.csv"
> exit 1
> EOF
$ bash sol/tmpdemo.sh; echo "exit=$?"; [[ -d "$(cat sol/last_tmp_path)" ]] && echo "still there" || echo "temp dir removed"
exit=1
temp dir removed
$ dry_run=true
$ run() { if [[ "$dry_run" == true ]]; then echo "DRY-RUN: $*"; else "$@"; fi; }
$ for f in practice-data/landing/orders_*.csv; do run mv "$f" archive/; done
DRY-RUN: mv practice-data/landing/orders_2026-03-01.csv archive/
DRY-RUN: mv practice-data/landing/orders_2026-03-02.csv archive/
DRY-RUN: mv practice-data/landing/orders_2026-03-03.csv archive/
DRY-RUN: mv practice-data/landing/orders_2026-03-04.csv archive/
$ bash -c 'set -e; n=$(grep -c NOPE practice-data/app.log); echo "n=$n"'; echo "exit=$?"
exit=1
$ bash -c 'set -e; n=$(grep -c NOPE practice-data/app.log || true); echo "n=$n"'
n=0
```
3. In terminal 1, run the locked script; in terminal 2, run it again. The second run's `mkdir "$lock_dir"` fails because the directory exists, so it logs "already running" and exits. When the first run finishes, its `trap` removes the lock.
5. `grep -c` **prints 0 but exits with status 1** when nothing matches. Under `set -e`, a failing command substitution in an assignment stops the script, so `echo` never runs. Fix: `|| true` (as above), or wrap it in an `if`.

## 12 Scheduling with cron
1. (a) `*/10 * * * *` (b) `30 1 * * *` (c) `0 8 1,15 * *` (d) `0 23 * * 1,4`
2. At minute 0 of every second hour (00:00, 02:00 … 22:00), Monday to Friday.
3. `15 3 * * * flock -n /tmp/cleanup.lock /opt/etl/bin/cleanup.sh >> /var/log/etl/cleanup.log 2>&1` (on a server running in UTC, or with `CRON_TZ=UTC` at the top of the crontab).
```console
$ env -i bash -c 'env' | cut -d= -f1 | sort
PWD
SHLVL
_
```
4. Only what bash sets itself (PWD, SHLVL, `_`). No HOME, USER, PATH from your profile, or cloud credentials.

## 13 Networking and Remote
```console
$ mkdir -p sol/keys && ssh-keygen -q -t ed25519 -N '' -C demo -f sol/keys/id_demo && ls sol/keys
id_demo
id_demo.pub
$ cut -d' ' -f1 sol/keys/id_demo.pub
ssh-ed25519
```
1. The **public** key (`id_demo.pub`) goes on the server (in `~/.ssh/authorized_keys`). The private key never leaves your machine.
2.
```text
Host dataproc-dev
    HostName 34.1.2.3
    User asha
    IdentityFile ~/.ssh/gcp_key
```
```console
$ (cd practice-data && python3 -m http.server 8766 >/dev/null 2>&1 &) ; sleep 1
$ curl -s http://localhost:8766/orders.csv | wc -l
13
$ pkill -f "http.server 8766"
```
4. `curl -s -o /dev/null -w '%{http_code}\n' https://example.com`
5. `nc -zv db.internal 5432` (alternatives: `curl -v telnet://db.internal:5432`, or `timeout 3 bash -c '</dev/tcp/db.internal/5432'` on Linux).

## 14 Archives Compression Disk
```console
$ tar -czf sol/practice.tar.gz --exclude='*.jsonl' practice-data && tar -tzf sol/practice.tar.gz | grep -c jsonl
0
$ tar -tzf sol/practice.tar.gz | grep -c "orders.csv"
1
$ cp practice-data/access.log sol/ && gzip -k sol/access.log && [[ $(wc -c < sol/access.log.gz) -lt $(wc -c < sol/access.log) ]] && echo "gz is smaller"
gz is smaller
$ head -n 1 practice-data/orders.csv > sol/header.csv
$ tail -n +2 practice-data/orders.csv | split -l 5 - sol/part_
$ for p in sol/part_??; do cat sol/header.csv "$p" > "$p.csv" && rm "$p"; done
$ wc -l sol/part_*.csv | awk '{print $1}'
6
6
3
15
```
4. `df -h /data` → `df -i /data` (inodes) → `sudo du -xh --max-depth=1 /data | sort -h | tail` (drill down) → `sudo find /data -xdev -type f -size +1G -exec ls -lh {} \;` → check for open-but-deleted files (`sudo lsof +L1`) → clean up safely (compress or move old logs, remove leftover temp/shuffle files, fix log rotation) → work out why it happened, and add monitoring.

## 15 Cloud and Data CLI
1. AWS CloudShell: `aws s3 mb s3://<unique-name>` → `aws s3 cp practice-data/landing/ s3://<name>/landing/orders/ --recursive --exclude "*" --include "*.csv"` → `aws s3 ls s3://<name>/ --recursive`.
2. `aws s3api list-objects-v2 --bucket B --prefix P | jq -r '.Contents[] | select(.Size > 1048576) | "\(.Key)\t\(.Size)"'`
3. `docker run -d --name pg -e POSTGRES_PASSWORD=practice -p 5432:5432 -v "$PWD/../chapter-01-sql/sample-data/postgresql.sql:/docker-entrypoint-initdb.d/init.sql:ro" postgres:16` (scripts in `/docker-entrypoint-initdb.d/` run on the container's first start).
4. `duckdb -c "SELECT UPPER(TRIM(status)) AS status, SUM(TRY_CAST(amount AS INT)) AS revenue FROM 'practice-data/orders.csv' GROUP BY 1 ORDER BY 2 DESC"`

## 16 Git Advanced
1. `git rebase -i HEAD~3`: change the second and third lines from `pick` to `squash` (or `s`), save, then edit the combined message.
2. During the conflict, edit the file so it contains both lines (`batch_size=2000` and `batch_size=5000`, or better, a single agreed value), delete the markers, then `git add file && git commit --no-edit`.
3. `git init --bare ../remote.git && git remote add origin ../remote.git && git push -u origin main` → commit the bad change and push → `git revert --no-edit HEAD && git push`. (Never `reset` + force-push on a shared branch.)
4. `git reset --hard HEAD~1` → `git reflog` (find the line `HEAD@{1}: commit: <your message>`) → `git reset --hard HEAD@{1}` (or `git branch rescue <hash>`).
5. Ignore at least: `.venv/`, `__pycache__/`, `.env`, `*.log`, `output/`, `spark-warehouse/`, `metastore_db/`, `logs/` (Airflow), `.ipynb_checkpoints/`. Prove it with `git check-ignore -v .env output/x.csv`.

---

# Exercise solutions

## One-liners
```console
$ awk '{print substr($9, 1, 1) "xx"}' practice-data/access.log | sort | uniq -c
13 2xx
4 4xx
3 5xx
$ awk '{print $7}' practice-data/access.log | sort | uniq -c | sort -rn | head -2
10 /api/orders
2 /health
$ awk '$7 == "/api/orders" {s += $11; n++} END {printf "%.3f\n", s / n}' practice-data/access.log
0.646
$ cut -d' ' -f1 practice-data/access.log | sort -u | wc -l
7
$ awk '$1 == "2026-03-01" && $2 >= "09:00:02" && $2 <= "09:00:05"' practice-data/app.log | wc -l
6
$ awk -F, 'NR > 1 {s = toupper($5); gsub(/ /, "", s); if (s != "DELIVERED") print}' practice-data/orders.csv
4,3,2026-02-15,7000,CANCELLED
7,1,2026-03-10,7000,SHIPPED
9,5,2026-03-25,,PENDING
$ awk '!seen[$0]++' practice-data/orders.csv | awk -F, 'NR > 1 && $4 ~ /^[0-9]+$/ {t[$2] += $4} END {for (c in t) print c, t[c]}' | sort -n
1 79800
2 21300
3 19800
4 60800
$ sort practice-data/orders.csv | uniq -cd
2 8,3,2026-03-22,12800,DELIVERED
$ awk 'BEGIN {print "run_id,seconds"} /run (finished|failed)/ {for (i = 1; i <= NF; i++) {split($i, kv, "="); if (kv[1] == "run_id") r = kv[2]; if (kv[1] == "seconds") s = kv[2]} print r "," s}' practice-data/app.log
run_id,seconds
a1,4.2
b1,4.0
a2,1.1
b2,3.0
$ awk '{print substr($4, 14, 5)}' practice-data/access.log | sort | uniq -c | sort -rn | head -1
4 10:00
$ awk -F, 'NR > 1 {printf "{\"customer_id\":%s,\"name\":\"%s\",\"city\":\"%s\"}\n", $1, $2, $3}' practice-data/customers.csv | head -1
{"customer_id":1,"name":"Anil","city":"Bangalore"}
$ awk -F, 'NR > 1 {printf "{\"customer_id\":%s,\"name\":\"%s\",\"city\":\"%s\"}\n", $1, $2, $3}' practice-data/customers.csv | jq -s 'length'
5
$ for f in practice-data/landing/*.csv; do printf '%s,%s,%s\n' "$(basename "$f")" "$(( $(wc -l < "$f") - 1 ))" "$(wc -c < "$f" | tr -d ' ')"; done
orders_2026-03-01.csv,5,195
orders_2026-03-02.csv,0,46
orders_2026-03-03.csv,2,121
orders_2026-03-04.csv,3,136
```
Notes: **O2**: four paths tie at 2 requests (`/health`, `/api/products`, `/api/orders/7`, `/api/customers`). For ties, `sort -rn` falls back to comparing whole lines in reverse, so `/health` wins. Ask about ties in an interview, or show them all (`awk '$1 >= 2'` after the count). **O7**: customer 2 includes order 10 (1,500), whose date is malformed. We only checked that the amounts are numeric. **O11**: building JSON with `printf` breaks if a value contains a quote; for real data, use `jq` or Python.

## Scripts
```console
$ cat > sol/check_landing.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> d="${1:?usage: check_landing.sh YYYY-MM-DD DIR}"; dir="${2:?usage: check_landing.sh YYYY-MM-DD DIR}"
> f="$dir/orders_$d.csv"
> if [[ -f "$f" ]] && (( $(wc -l < "$f") > 1 )); then
>   echo "OK: $f has $(( $(wc -l < "$f") - 1 )) data rows"
> else
>   echo "MISSING or EMPTY: $f" >&2; exit 1
> fi
> EOF
$ bash sol/check_landing.sh 2026-03-04 practice-data/landing; echo "exit=$?"
OK: practice-data/landing/orders_2026-03-04.csv has 3 data rows
exit=0
$ bash sol/check_landing.sh 2026-03-02 practice-data/landing; echo "exit=$?"
MISSING or EMPTY: practice-data/landing/orders_2026-03-02.csv
exit=1
$ cat > sol/disk_alert.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> threshold="${1:?usage: disk_alert.sh PERCENT}"
> df -P | awk -v t="$threshold" 'NR > 1 {use = $5; sub("%", "", use); if (use + 0 >= t) print $NF " " use "%"}'
> EOF
$ bash sol/disk_alert.sh 101 | wc -l
0
$ bash sol/disk_alert.sh 0 | head -1 | grep -c '%$'
1
$ cat > sol/compress_old_logs.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> dir="${1:?usage: compress_old_logs.sh DIR DAYS}"; days="${2:?usage: compress_old_logs.sh DIR DAYS}"
> find "$dir" -type f -name "*.log" -mtime +"$days" -print -exec gzip {} \;
> EOF
$ mkdir -p sol/logs && touch sol/logs/new.log && touch -t 202601010000 sol/logs/old.log
$ bash sol/compress_old_logs.sh sol/logs 7
sol/logs/old.log
$ ls sol/logs
new.log
old.log.gz
$ cat > sol/backfill.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> start="${1:?usage: backfill.sh START END CMD...}"; end="${2:?}"; shift 2
> dates=$(python3 -c "import datetime as t,sys; s,e=map(t.date.fromisoformat,sys.argv[1:]); print(*[s+t.timedelta(n) for n in range((e-s).days+1)])" "$start" "$end")
> ok=0; failed=0
> for d in $dates; do
>   if "$@" "$d"; then ok=$(( ok + 1 )); else failed=$(( failed + 1 )); echo "FAILED for $d" >&2; fi
> done
> echo "$ok ok, $failed failed"
> (( failed == 0 ))
> EOF
$ bash sol/backfill.sh 2026-02-27 2026-03-01 echo "loading"
loading 2026-02-27
loading 2026-02-28
loading 2026-03-01
3 ok, 0 failed
$ bash sol/backfill.sh 2026-03-01 2026-03-02 false; echo "exit=$?"
FAILED for 2026-03-01
FAILED for 2026-03-02
0 ok, 2 failed
exit=1
$ cat > sol/retry.sh <<'EOF'
> #!/usr/bin/env bash
> set -uo pipefail
> max="${1:?usage: retry.sh MAX DELAY CMD...}"; delay="${2:?}"; shift 2
> for (( attempt = 1; ; attempt++ )); do
>   "$@" && exit 0
>   rc=$?
>   if (( attempt >= max )); then echo "giving up after $attempt attempts (exit $rc)" >&2; exit "$rc"; fi
>   echo "attempt $attempt failed (exit $rc); sleeping ${delay}s" >&2
>   sleep "$delay"; delay=$(( delay * 2 ))
> done
> EOF
$ bash sol/retry.sh 3 0 false; echo "exit=$?"
attempt 1 failed (exit 1); sleeping 0s
attempt 2 failed (exit 1); sleeping 0s
giving up after 3 attempts (exit 1)
exit=1
$ bash sol/retry.sh 3 0 true; echo "exit=$?"
exit=0
$ cat > sol/wait_for_file.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> path="${1:?usage: wait_for_file.sh PATH TIMEOUT}"; timeout="${2:?}"
> waited=0
> until [[ -e "$path" ]]; do
>   if (( waited >= timeout )); then echo "timed out after ${timeout}s waiting for $path" >&2; exit 1; fi
>   sleep 1; waited=$(( waited + 1 ))
> done
> echo "found $path"
> EOF
$ (sleep 1; touch sol/arrived.flag) & bash sol/wait_for_file.sh sol/arrived.flag 5
found sol/arrived.flag
$ bash sol/wait_for_file.sh sol/never.flag 1; echo "exit=$?"
timed out after 1s waiting for sol/never.flag
exit=1
$ cat > sol/csv_profile.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> f="${1:?usage: csv_profile.sh FILE}"
> awk -F, -v file="$f" '
>   NR == 1 { cols = NF; header = $0; for (i = 1; i <= NF; i++) name[i] = $i; next }
>   { rows++; for (i = 1; i <= cols; i++) if ($i ~ /^[[:space:]]*$/) empty[i]++ }
>   END {
>     print "file: " file; print "rows: " rows; print "columns: " cols " (" header ")"
>     out = ""; for (i = 1; i <= cols; i++) if (empty[i]) out = out " " name[i] "=" empty[i]
>     print "empty values:" (out == "" ? " none" : out)
>   }' "$f"
> EOF
$ bash sol/csv_profile.sh practice-data/orders.csv
file: practice-data/orders.csv
rows: 12
columns: 5 (order_id,customer_id,order_date,amount,status)
empty values: amount=1
$ cat > sol/compare_keys.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> a="${1:?usage: compare_keys.sh A.csv B.csv}"; b="${2:?}"
> keys() { tail -n +2 "$1" | cut -d, -f1 | LC_ALL=C sort -u; }
> echo "only in $(basename "$a"):"; comm -23 <(keys "$a") <(keys "$b") | sed 's/^/  /'
> echo "only in $(basename "$b"):"; comm -13 <(keys "$a") <(keys "$b") | sed 's/^/  /'
> EOF
$ bash sol/compare_keys.sh practice-data/landing/orders_2026-03-01.csv practice-data/landing/orders_2026-03-04.csv
only in orders_2026-03-01.csv:
1
2
3
4
5
only in orders_2026-03-04.csv:
10
8
9
$ cat > sol/split_csv.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> f="${1:?usage: split_csv.sh FILE N PREFIX}"; n="${2:?}"; prefix="${3:?}"
> header=$(head -n 1 "$f")
> tail -n +2 "$f" | split -l "$n" - "${prefix}tmp_"
> i=0
> for part in "${prefix}"tmp_*; do
>   i=$(( i + 1 )); { echo "$header"; cat "$part"; } > "${prefix}${i}.csv"; rm "$part"
> done
> echo "wrote $i files"
> EOF
$ bash sol/split_csv.sh practice-data/orders.csv 5 sol/orders_part_
wrote 3 files
$ head -n 1 sol/orders_part_3.csv && wc -l < sol/orders_part_3.csv
order_id,customer_id,order_date,amount,status
3
$ cat > sol/parallel_load.sh <<'EOF'
> #!/usr/bin/env bash
> set -euo pipefail
> xargs -P 2 -I{} sh -c 'sleep 1; echo "loaded {}"'
> EOF
$ start=$(date +%s); printf 'orders\ncustomers\nproducts\n' | bash sol/parallel_load.sh | sort; echo "took $(( $(date +%s) - start ))s"
loaded customers
loaded orders
loaded products
took ...s
```
Notes: **S4**: the date is appended as the **last** argument of the command, so the command must accept the date last. The second call shows that a failing date is reported, the remaining dates still run, and the overall exit code is 1. **S8**: `10` sorts before `8` because `comm` needs **text** ordering (`LC_ALL=C sort`), not numeric. **S10**: 3 tasks, 2 at a time, take ~2 seconds instead of 3.

## Git
```console
$ mkdir sol/repo && cd sol/repo && git init -q -b main && git config user.name Asha && git config user.email asha@example.com
$ printf 'id,amount\n1,100\n' > orders.csv && git add . && git commit -q -m "first"
$ printf 'notes\n' > NOTES.md && git add . && git commit -q -m "add notes"
$ printf 'id,amount\n1,150\n' > orders.csv && git commit -q -am "update amount"
$ git reset -q --soft HEAD~1 && git status --short
M  orders.csv
$ git commit -q -m "update amount (again)"
$ git log --oneline -- orders.csv | wc -l
2
$ git switch -q -c hotfix "$(git rev-list --max-parents=0 HEAD)" && git log --oneline | wc -l
1
$ git switch -q main && git blame -L 2,2 orders.csv
... (Asha ... 2) 1,150
$ git log -1 --format=%s "$(git blame -L 2,2 --porcelain orders.csv | head -1 | cut -d' ' -f1)"
update amount (again)
$ cd ../..
```
- **G1**: `git reset --soft HEAD~1` keeps the changes staged (`M ` in the first column).
- **G2**: `git log --oneline -- orders.csv` (the `--` separates paths from options).
- **G3**: `git rev-list --max-parents=0 HEAD` gives the root commit's hash.
- **G4**: `git blame -L 2,2 file` shows the commit, author and date of line 2; `git show <hash>` gives the full change.

## Troubleshooting
**T1: works by hand, fails in cron**
1. Check that cron ran it: `grep CRON /var/log/syslog` / `journalctl -u cron`.
2. Read the job's own log. If there's none, add `>> /var/log/job.log 2>&1` to the crontab line.
3. Reproduce cron's environment: `env -i HOME=$HOME PATH=/usr/bin:/bin bash -c '/path/script.sh'`.
4. The usual fixes: absolute paths (or `cd "$(dirname "$0")"`), set `PATH` and the env vars in the script or crontab, escape `%` in the crontab, check the time zone, and use credentials that don't depend on your login session.

**T2: /data is 100% full**
`df -h /data` and `df -i /data` → `sudo du -xh --max-depth=1 /data | sort -h | tail` (drill down) → the usual suspects: task logs, temp/shuffle files left by failed runs, old exports → `sudo lsof +L1` for deleted-but-open files → free space safely (compress or move old logs, delete temp files from failed runs) → fix the cause: log retention/rotation, cleanup tasks, alerts at 80%.

**T3: slow server, runaway process**
`uptime` (load vs `nproc`) → `top`/`htop` sorted by CPU and memory → `ps -o pid,ppid,user,%cpu,%mem,etime,cmd -p <pid>` to identify it → `lsof -p <pid>` (what it's touching) → for a stuck job: `kill <pid>` (SIGTERM), wait, then `kill -9` only if needed → check `dmesg` for OOM kills, and `iostat` if it's I/O-bound → find out why (a bad query? an infinite loop? too many parallel jobs?).

**T4: EMR can't reach PostgreSQL**
`nslookup db-host` (DNS) → `nc -zv db-host 5432` from the EMR node: **refused** = PostgreSQL is down or listening on another port; **timeout** = a security group, NACL, route or VPC peering problem → check the database security group allows the EMR security group on 5432 → check `pg_hba.conf` / database allowed IPs → check credentials and SSL settings (`psql "host=… sslmode=require"`) → check recent changes (a rotated password, a new subnet, a failover endpoint).

---

## Clean up
```console
$ rm -rf sol
```

---

**Next:** [20: Linux, Shell & Git Interview Questions (with answers)](20-interview-questions.md)
