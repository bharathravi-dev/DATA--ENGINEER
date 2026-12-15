# 06: Pipes, Redirection & Exit Codes ⭐

## What you'll learn
- The three standard streams: stdin, stdout, stderr
- Redirection: `>`, `>>`, `<`, `2>`, `2>&1`, `&>`, `/dev/null`
- Pipes `|` and `tee`
- Exit codes, `$?`, `&&`, `||`, and `set -o pipefail`
- Here-documents and here-strings
- Command substitution `$( )` and process substitution `<( )`

---

## 1. Three streams

Every program starts with three open streams:
```
             ┌─────────────┐
  stdin (0) ─►   program   ├─► stdout (1)   normal output
             │             ├─► stderr (2)   errors and diagnostics
             └─────────────┘
```
By default, stdin is the keyboard and stdout and stderr both go to the terminal. That's why you see errors mixed in with output. Redirection lets you send each stream somewhere else.

---

## 2. Redirection

```console
$ mkdir -p out
$ grep ERROR practice-data/app.log > out/errors.txt
$ wc -l < out/errors.txt
3
$ echo "extra line" >> out/errors.txt
$ wc -l < out/errors.txt
4
$ ls practice-data/nope.csv 2> out/err.txt
$ cat out/err.txt
ls: ...nope.csv...No such file or directory
$ ls practice-data/orders.csv practice-data/nope.csv > out/all.txt 2>&1
$ cat out/all.txt
ls: ...nope.csv...No such file or directory
practice-data/orders.csv
$ ls practice-data/nope.csv 2>/dev/null || echo "file missing"
file missing
```
| Syntax | Meaning |
|---|---|
| `cmd > file` | stdout to a file (**overwrite**) |
| `cmd >> file` | stdout to a file (**append**) |
| `cmd < file` | Read stdin from a file |
| `cmd 2> file` | stderr to a file |
| `cmd > file 2>&1` | stdout to the file, **then** stderr to wherever stdout goes (so both end up in the file) |
| `cmd &> file` | Both (a bash shortcut) |
| `cmd 2>/dev/null` | Throw the errors away |
| `cmd > /dev/null 2>&1` | Silence everything (common in cron) |

⚠️ **Order matters:** `cmd 2>&1 > file` sends stderr to the *terminal* (wherever stdout pointed at that moment) and only stdout to the file. Write it as `> file 2>&1`.
⚠️ `cmd > file` **truncates the file first**, so `sort data.csv > data.csv` destroys the data. Write to a new file, then `mv` it over the original.
`set -o noclobber` makes `>` refuse to overwrite existing files (use `>|` to force it).

---

## 3. Pipes

`|` connects one command's **stdout** to the next command's **stdin**. The commands run **at the same time**, streaming data through memory, so pipelines handle files bigger than RAM.
```console
$ cat practice-data/access.log | awk '{print $9}' | sort | uniq -c | sort -rn | head -1
12 200
$ awk '{print $9}' practice-data/access.log | sort | uniq -c | sort -rn | head -1
12 200
```
(The second version skips the needless `cat`: "useless use of cat". Most commands read files directly.)

**Pipes carry stdout only.** To pipe errors too: `cmd 2>&1 | grep …` (or `cmd |& grep …` in bash).

### tee: save AND pass along
```console
$ grep -c ERROR practice-data/app.log | tee out/error_count.txt
3
$ cat out/error_count.txt
3
```
```bash
./run_pipeline.sh 2>&1 | tee -a logs/run_$(date +%F).log      # watch the output live AND keep a log file
```

---

## 4. ⭐ Exit codes

Every command finishes with an **exit code**: `0` = success; anything else (1–255) = failure. `$?` holds the last command's code.
```console
$ grep -q DELIVERED practice-data/orders.csv
$ echo $?
0
$ grep -q LOST practice-data/orders.csv
$ echo $?
1
$ ls practice-data/nope.csv 2>/dev/null
$ echo $?
...
$ true; echo $?
0
$ false; echo $?
1
```
(`grep` returns 1 for "no match" and 2 for real errors. `ls` on a missing file returns 1 on macOS and 2 on Linux; any non-zero value means failure.)

**Why it matters:** schedulers (cron, Airflow's BashOperator, Databricks jobs, CI pipelines) decide success or failure **from the exit code**. A script that hits an error but exits 0 looks "successful", and bad data flows downstream. Chapter 2's ETL project returns 1 on data-quality failures for exactly this reason.

### && and ||
```console
$ mkdir -p out/archive && echo "archive ready"
archive ready
$ test -f practice-data/nope.csv && echo "found" || echo "not found"
not found
$ grep -q ERROR practice-data/app.log && echo "ALERT: errors found"
ALERT: errors found
```
| Syntax | Runs the second command if… |
|---|---|
| `a && b` | `a` succeeded |
| `a \|\| b` | `a` failed |
| `a ; b` | Always (sequential) |
| `a && b \|\| c` | ⚠️ Not a true if/else: `c` also runs if `b` fails. Use `if` in scripts |

### ⭐ pipefail: a pipeline's exit code
By default, a pipeline's exit code is that of the **last** command, so failures earlier in the pipe are hidden:
```console
$ cat practice-data/nope.csv 2>/dev/null | sort | head -1; echo "exit=$?"
exit=0
$ set -o pipefail
$ cat practice-data/nope.csv 2>/dev/null | sort | head -1; echo "exit=$?"
exit=1
$ set +o pipefail
```
**Always use `set -o pipefail` in scripts** (part of `set -euo pipefail`, file 11). Otherwise `curl api | jq … > out.json` "succeeds" even when curl failed.

---

## 5. Here-documents and here-strings

```console
$ cat > out/config.ini <<EOF
> [pipeline]
> env = dev
> run_date = 2026-03-01
> EOF
$ cat out/config.ini
[pipeline]
env = dev
run_date = 2026-03-01
$ tr '[:lower:]' '[:upper:]' <<< "shipped"
SHIPPED
```
- `<<EOF … EOF` feeds multiple lines as stdin (great for generating config files or SQL in scripts).
- `<<'EOF'` (quoted) disables variable expansion inside; the text is taken literally.
- `<<-EOF` allows indenting the body with tabs.
- `<<< "text"` (a here-string) feeds a single string.

```bash
psql "$DB_URL" <<SQL
SELECT status, COUNT(*) FROM orders WHERE order_date = '${RUN_DATE}' GROUP BY status;
SQL
```

---

## 6. Command substitution and process substitution

### $( ): use a command's output as a value
```console
$ rows=$(tail -n +2 practice-data/orders.csv | wc -l | tr -d ' ')
$ echo "orders file has $rows data rows"
orders file has 12 data rows
$ echo "newest landing file: $(ls practice-data/landing/orders_*.csv | sort | tail -1)"
newest landing file: practice-data/landing/orders_2026-03-04.csv
```
(The old backtick syntax `` `cmd` `` does the same, but `$( )` nests and reads better.)

### <( ): treat a command's output as a file
```console
$ diff <(cut -d, -f1 practice-data/landing/orders_2026-03-01.csv) <(cut -d, -f1 practice-data/landing/orders_2026-03-04.csv)
2,6c2,4
< 1
< 2
< 3
< 4
< 5
---
> 8
> 9
> 10
```
Perfect for comparing the output of two commands (source vs target ids, two schemas…) without temp files. (`<( )` works in bash and zsh, not in plain sh.)

---

## Clean up
```console
$ rm -r out
```

---

## Common mistakes
1. `> file` when you meant `>>` (overwrites the log)
2. `2>&1 > file` in the wrong order
3. `sort f > f` (empties the file)
4. Ignoring exit codes; scripts that always exit 0
5. No `pipefail`, so failures inside pipelines are hidden
6. `a && b || c` used as if/else
7. Unquoted `$( )` results containing spaces (file 10)

## Interview questions
1. What are stdin, stdout and stderr? What are their file descriptor numbers?
2. What does `> file 2>&1` do? Why does the order matter?
3. What is `/dev/null`?
4. What does an exit code of 0 mean? How do you check it?
5. What does `set -o pipefail` do, and why should you use it?
6. Difference between `|`, `&&`, `||` and `;`?
7. What's a here-document? When would you use one?
8. How do you save a command's output to a file while still seeing it on screen?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#06-pipes-and-redirection))
1. Run `ls practice-data/orders.csv practice-data/missing.csv`, sending normal output to `found.txt` and errors to `missing.txt`.
2. Write a one-liner that prints "OK" if `app.log` contains no ERROR lines, and otherwise "FAILED (n errors)".
3. Show that without `pipefail`, `false | true` exits 0, and with it, 1.
4. Use a here-document to create a 3-line YAML file containing `env`, `bucket` and `run_date`, where `run_date` comes from a shell variable.
5. Use process substitution and `comm` to list the customer ids in `customers.csv` that have no orders in `orders.csv`.

**Next:** [07-permissions-and-users.md](07-permissions-and-users.md)
