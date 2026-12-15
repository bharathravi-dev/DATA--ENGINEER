# 12: Scheduling with cron

## What you'll learn
- The crontab format, with examples you'll actually use
- Editing and listing cron jobs
- ⚠️ Why scripts that work in your terminal fail in cron (environment, PATH, cwd, time zone)
- Logging and alerting for cron jobs
- Overlap protection and missed runs
- cron vs Airflow / Databricks Workflows: when to use which
- Cron expressions elsewhere (Airflow, Databricks, Kubernetes CronJobs, cloud schedulers)

---

## 1. crontab format

```
┌───────────── minute        (0–59)
│ ┌─────────── hour          (0–23)
│ │ ┌───────── day of month  (1–31)
│ │ │ ┌─────── month         (1–12 or JAN–DEC)
│ │ │ │ ┌───── day of week   (0–7, where 0 and 7 = Sunday, or SUN–SAT)
│ │ │ │ │
* * * * *  command to run
```
| Symbol | Meaning | Example |
|---|---|---|
| `*` | Every value | `* * * * *` = every minute |
| `,` | A list | `0 9,18 * * *` = 09:00 and 18:00 |
| `-` | A range | `0 9-17 * * 1-5` = hourly 09:00–17:00, Monday–Friday |
| `/` | A step | `*/15 * * * *` = every 15 minutes |

### Common schedules
| Schedule | Expression |
|---|---|
| Every day at 02:00 | `0 2 * * *` |
| Every 15 minutes | `*/15 * * * *` |
| Every hour, at minute 5 | `5 * * * *` |
| Weekdays at 06:30 | `30 6 * * 1-5` |
| Every Sunday at 03:00 | `0 3 * * 0` |
| The 1st of every month at 00:10 | `10 0 1 * *` |
| Every 6 hours | `0 */6 * * *` |
| Shortcuts | `@reboot`, `@hourly`, `@daily`, `@weekly`, `@monthly` |

⚠️ **The day-of-month and day-of-week trap:** if **both** fields are restricted (`0 0 1 * 1`), cron runs when **either** matches (the 1st of the month **or** every Monday), not both.
⚠️ **There's no "last day of the month" in standard cron.** Schedule for days 28–31 and check in the script: `[[ $(date -d tomorrow +%d) == 01 ]]` (GNU date).

Use crontab.guru to check expressions in plain English.

---

## 2. Managing cron jobs

```bash
crontab -e            # edit YOUR crontab (opens an editor)
crontab -l            # list your jobs
crontab -l > crontab.backup    # back them up
crontab -r            # ⚠️ REMOVES all your jobs (next to -e on the keyboard!)
sudo crontab -u etl_user -l    # another user's jobs
ls /etc/cron.d/       # system-wide job files (these include a user field)
```
A realistic crontab entry:
```bash
# m  h  dom mon dow  command
  0  2   *   *   *   /opt/etl/bin/ingest.sh --run-date "$(date -d yesterday +\%F)" >> /var/log/etl/ingest.log 2>&1
```
Notes:
- **Use absolute paths** everywhere: the script, the data and the log.
- **`%` is special in crontab** (it means a newline), so escape it as `\%` (as in `+\%F` above).
- `>> log 2>&1` captures stdout and stderr. Without it, the output is emailed (if mail is set up) or lost.

---

## 3. ⚠️ Why it works in the terminal but fails in cron

cron runs your command in a **minimal environment**:
| Difference | In your terminal | In cron | Fix |
|---|---|---|---|
| `PATH` | Includes `/usr/local/bin`, your venv, `~/.local/bin` | Often just `/usr/bin:/bin` | Set `PATH=…` at the top of the crontab, or use absolute paths (`/opt/etl/.venv/bin/python`) |
| Environment variables | From `.bashrc` / `.zshrc` | **Not loaded** | Set them in the script, in an env file you source, or at the top of the crontab |
| Shell | bash / zsh | `/bin/sh` (dash on Ubuntu) | Use a bash script with a shebang, or `SHELL=/bin/bash` in the crontab |
| Current directory | Wherever you are | Your **home directory** | `cd "$(dirname "$0")"`, or absolute paths (`SCRIPT_DIR`, file 11) |
| Time zone | Your laptop's | The **server's** (often UTC) | Know which it is; `CRON_TZ=Asia/Kolkata` (some crons); keep schedules in UTC |
| Interactive prompts | You can answer them | No terminal: the job hangs or fails | Non-interactive flags (`-y`, `--batch`) |
| Credentials | Your SSO session, ssh-agent | None | Service accounts, instance roles, secret files |

A crontab header that avoids most of these problems:
```bash
SHELL=/bin/bash
PATH=/opt/etl/.venv/bin:/usr/local/bin:/usr/bin:/bin
MAILTO=data-alerts@example.com
CRON_TZ=UTC
```
**Test your job the way cron runs it:**
```bash
env -i HOME="$HOME" PATH=/usr/bin:/bin SHELL=/bin/sh bash -c '/opt/etl/bin/ingest.sh --run-date 2026-03-01'
```
`env -i` starts with an **empty** environment, much like cron, so missing variables show up immediately.
```console
$ env -i bash -c 'echo "HOME=[${HOME:-}] USER=[${USER:-}] AWS_PROFILE=[${AWS_PROFILE:-}]"'
HOME=[] USER=[] AWS_PROFILE=[]
```
(Nothing from your login session is there. If your script relies on one of these variables, it fails in a clean environment, just as it would in cron.)

---

## 4. Logging, alerting and overlap

- **Log every run** with a timestamp, the parameters, the counts and the exit code (file 11's `log` function).
- **Alert on failure**: a non-zero exit code plus `MAILTO`, or a `trap` that posts to Slack/Teams with `curl` (a webhook), or a monitoring service that alerts when a run **doesn't happen** ("dead man's switch": healthchecks.io and similar).
- **Rotate logs** so the disk doesn't fill up: `logrotate` (file 14).
- **Prevent overlap**: if a run takes longer than the interval, two copies run at once. Use a lock (file 11), or `flock` in the crontab line itself:
```bash
*/15 * * * * flock -n /tmp/sync.lock /opt/etl/bin/sync.sh >> /var/log/etl/sync.log 2>&1
```
- **Missed runs:** if the server is down at 02:00, cron does **not** run the job later. That's why backfill parameters (`--run-date`) and idempotent jobs matter. (`anacron` handles daily/weekly jobs on machines that are sometimes off.)

### Where do cron logs go?
```bash
grep CRON /var/log/syslog          # Ubuntu/Debian: did cron START the job?
journalctl -u cron --since today   # systemd systems (the service may be called crond)
```
cron only logs that it **started** the job. Your script's own output is wherever you redirected it.

---

## 5. cron vs an orchestrator

| | cron | Airflow / Databricks Workflows / Dagster / Prefect |
|---|---|---|
| Setup | Built into every Linux box | Needs a service (or a managed one) |
| Dependencies between tasks | ❌ (only by timing guesses) | ✅ DAGs: run B after A succeeds |
| Retries | ❌ (build them into the script) | ✅ Per task |
| Backfills | Manual loops | ✅ Built in (`airflow dags backfill`) |
| Monitoring / UI / history | ❌ (log files) | ✅ |
| Alerting | MAILTO, DIY | ✅ |
| Distributed workers | ❌ (one machine) | ✅ |
| Best for | Simple, independent housekeeping: log cleanup, a single sync, server maintenance | **Data pipelines** with dependencies, SLAs and many tasks |

**In interviews:** "For production data pipelines, I'd use an orchestrator (Airflow, Databricks Workflows) for dependencies, retries, backfills and visibility. cron is fine for simple, independent maintenance jobs." (Airflow is in Phase 3 of your course.)

### Cron syntax beyond crontab
The same 5-field expressions appear everywhere:
| Tool | Example |
|---|---|
| Airflow | `schedule="0 2 * * *"` (or presets like `"@daily"`) |
| Databricks Jobs | Quartz cron (**6–7 fields with seconds**): `0 0 2 * * ?` |
| Kubernetes CronJob | `schedule: "0 2 * * *"` |
| AWS EventBridge | `cron(0 2 * * ? *)` (6 fields, with `?`) |
| GitHub Actions | `on: schedule: - cron: "0 2 * * *"` (UTC) |
| Azure Data Factory | Schedule triggers (UI/JSON recurrence) |

⚠️ Quartz and EventBridge formats differ from classic cron (a seconds field, `?`, and different day-of-week numbering). Check the docs of the tool you're using.

---

## Common mistakes
1. Relative paths, or relying on `.bashrc` variables
2. An unescaped `%` in the crontab line
3. No output redirection (output lost, or mail spool fills up)
4. Assuming the server time zone is your local time zone
5. `crontab -r` instead of `-e`
6. No overlap protection for frequent jobs
7. Using cron for multi-step pipelines that need dependencies and retries

## Interview questions
1. Explain the five cron fields. Write "every weekday at 06:30".
2. A script works manually but fails in cron. What do you check?
3. How do you capture a cron job's output and errors?
4. How do you stop a cron job from overlapping with its previous run?
5. What happens to a cron job if the server was down at the scheduled time?
6. cron vs Airflow: when would you use each?
7. What does `*/15` mean?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#12-scheduling-with-cron))
1. Write cron expressions for: (a) every 10 minutes, (b) 01:30 daily, (c) 08:00 on the 1st and 15th of each month, (d) every Monday and Thursday at 23:00.
2. What does `0 */2 * * 1-5` mean?
3. Write a complete crontab line that runs `/opt/etl/bin/cleanup.sh` every day at 03:15 UTC, appends all its output to `/var/log/etl/cleanup.log`, and can't overlap with itself.
4. Using `env -i`, show which environment variables a clean environment has.

**Next:** [13-networking-and-remote.md](13-networking-and-remote.md)
