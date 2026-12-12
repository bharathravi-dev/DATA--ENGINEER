# 18: Practice Exercises

> **30 exercises**: one-liners on the practice data, small scripts, Git tasks and troubleshooting scenarios. Run everything from the `chapter-03-linux-shell/` folder.
> Solutions: [19-solutions.md](19-solutions.md#exercise-solutions). **Try each one for at least 10 minutes before looking.**

---

## One-liners (O1–O12): answer each with a single pipeline

| # | Question | Data |
|---|---|---|
| O1 | Count the requests per HTTP status **class** (2xx, 4xx, 5xx) | `access.log` |
| O2 | The top 2 endpoints (paths) by request count | `access.log` |
| O3 | The average response time (field 11) of requests to exactly `/api/orders`, to 3 decimals | `access.log` |
| O4 | How many distinct client IPs are there? | `access.log` |
| O5 | How many log lines fall between 09:00:02 and 09:00:05 (inclusive) on 2026-03-01? | `app.log` |
| O6 | Print the order rows whose status (ignoring case and spaces) is **not** DELIVERED | `orders.csv` |
| O7 | The total valid (numeric) amount per customer, after removing exact duplicate rows | `orders.csv` |
| O8 | Find the duplicated lines and how often each appears | `orders.csv` |
| O9 | Produce a CSV `run_id,seconds` for every run that finished or failed | `app.log` |
| O10 | The busiest minute (HH:MM) and its request count | `access.log` |
| O11 | Convert `customers.csv` to JSON Lines using awk, and check the result with jq | `customers.csv` |
| O12 | Print a report `file,data_rows,bytes` for each landing CSV | `landing/` |

## Scripts (S1–S10): write a bash script with strict mode for each

| # | Script | Behaviour |
|---|---|---|
| S1 | `check_landing.sh DATE DIR` | Exit 0 and print the row count if `DIR/orders_DATE.csv` exists and has data rows; otherwise print an error to stderr and exit 1 |
| S2 | `disk_alert.sh THRESHOLD` | Print every mount point whose usage is ≥ THRESHOLD% (use the portable `df -P`) |
| S3 | `compress_old_logs.sh DIR DAYS` | gzip the `*.log` files older than DAYS days; leave newer ones alone |
| S4 | `backfill.sh START END CMD…` | Run `CMD… DATE` for every date from START to END inclusive; continue on failure; print `N ok, M failed` and exit 1 if any failed |
| S5 | `retry.sh MAX DELAY CMD…` | Retry CMD up to MAX times, doubling the delay; exit with CMD's final status |
| S6 | `wait_for_file.sh PATH TIMEOUT` | Poll every second until PATH exists (exit 0) or TIMEOUT seconds pass (exit 1), like an Airflow FileSensor |
| S7 | `csv_profile.sh FILE` | Print the row count (excluding the header), the column count and names, and the empty-value count per column (only columns with empties) |
| S8 | `compare_keys.sh A.csv B.csv` | Print the first-column keys only in A and only in B (ignoring headers) |
| S9 | `split_csv.sh FILE N PREFIX` | Split the data rows into files of N rows, **each with the header** |
| S10 | `parallel_load.sh` | Read table names from stdin and "load" them (simulate with `sleep 1; echo loaded X`), at most 2 at a time |

## Git (G1–G4): use a scratch repository with a few commits

| # | Task |
|---|---|
| G1 | Undo the last commit but keep its changes staged |
| G2 | List only the commits that changed `orders.csv` |
| G3 | Create a `hotfix` branch starting from the **first** commit in the repo |
| G4 | Find out who last changed line 2 of `orders.csv`, and in which commit |

## Troubleshooting scenarios (T1–T4): explain your steps and commands

| # | Scenario |
|---|---|
| T1 | Your ingestion script works when you run it by hand but fails every night in cron |
| T2 | An alert says `/data` is 100% full on the Airflow worker |
| T3 | A server is very slow; you suspect a runaway process |
| T4 | A pipeline on an EMR cluster suddenly can't connect to the PostgreSQL source |

---

**Next:** [19-solutions.md](19-solutions.md)
