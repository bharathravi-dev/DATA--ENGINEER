# 08: Processes, Jobs & Services

## What you'll learn
- What a process is: PIDs, parent and child processes
- Seeing processes: `ps`, `pgrep`, `top` / `htop`
- Signals: `kill`, `kill -9`, SIGTERM vs SIGKILL, `Ctrl+C`
- Background jobs: `&`, `jobs`, `fg`, `bg`, `wait`
- Keeping jobs running after logout: `nohup`, `screen` / `tmux`
- Memory and CPU checks: `free`, `uptime`, `lsof`
- Services with `systemctl` and `journalctl`

---

## 1. Processes

A **process** is a running program. Each one has:
- a **PID** (process id) and a **PPID** (its parent's PID)
- an **owner** (user)
- a **state** (running, sleeping, stopped, zombie)
- its own memory, environment variables and open files

When you run `python etl.py` from bash, bash is the parent and python is the child.
```console
$ echo "this shell's PID is a number: $$" | grep -Eo "[0-9]+$" | wc -l
1
$ sleep 30 &
$ ps -p $! -o comm=
sleep
$ kill $!
$ wait $! 2>/dev/null; echo "exit code: $?"
...Terminated...
exit code: 143
```
(The shell prints a job notice such as `[1]+ Terminated  sleep 30` when it notices the job ended. `$$` = the current shell's PID; `$!` = the PID of the last background command. A process killed by a signal exits with **128 + the signal number**: 143 = 128 + 15 (SIGTERM), and 137 = 128 + 9 (SIGKILL). You'll see **137** a lot when containers or Spark executors are killed for using too much memory.)

---

## 2. Seeing processes

```bash
ps aux                          # all processes: USER PID %CPU %MEM … COMMAND
ps aux | grep [s]park           # find Spark processes (the [s] trick hides the grep itself)
ps -ef --forest                 # (Linux) parent/child tree
pgrep -fl airflow               # PIDs + commands matching "airflow"
pgrep -u spark                  # processes owned by user spark
top                             # live view (q to quit; P = sort by CPU, M = by memory)
htop                            # nicer live view (install it)
```
Reading `ps aux` columns:
| Column | Meaning |
|---|---|
| `%CPU` / `%MEM` | Resource usage |
| `VSZ` / `RSS` | Virtual / resident (actual RAM) memory in KB |
| `STAT` | `R` running, `S` sleeping, `D` waiting on disk I/O, `Z` zombie, `T` stopped |
| `START` / `TIME` | Start time / CPU time used |

---

## 3. Signals & kill

You stop or control processes by sending them **signals**:
| Signal | Number | Meaning | Sent by |
|---|---|---|---|
| `SIGTERM` | 15 | "Please stop": the process can clean up (flush files, release locks) | `kill PID` (the default) |
| `SIGINT` | 2 | Interrupt | `Ctrl+C` |
| `SIGKILL` | 9 | **Stop immediately**: no cleanup is possible | `kill -9 PID` |
| `SIGHUP` | 1 | Terminal closed / "reload your config" | Logout, `kill -HUP` |
| `SIGSTOP` / `SIGCONT` | 19 / 18 | Pause / resume | `Ctrl+Z`, `kill -STOP` |

```bash
kill 12345               # polite: SIGTERM
kill -9 12345            # force: only if SIGTERM didn't work after a few seconds
pkill -f "spark-submit.*orders"     # kill by matching the command line
killall python3          # every process with that name (careful!)
```
**Always try SIGTERM first.** `kill -9` can leave half-written files, stale lock files and uncommitted transactions behind, which is why scripts clean up in a `trap` handler (file 11).

---

## 4. Background jobs

```console
$ sleep 2 &
$ jobs | wc -l
1
$ wait
$ jobs | wc -l
0
```
| Command | Does |
|---|---|
| `cmd &` | Run it in the background; the prompt comes back immediately |
| `jobs` | List this shell's background jobs |
| `fg %1` | Bring job 1 to the foreground |
| `Ctrl+Z` then `bg` | Pause the foreground job, then continue it in the background |
| `wait` | Wait for all background jobs to finish |
| `wait $pid` | Wait for one job (and get its exit code) |

### Simple parallelism in scripts
```bash
for table in orders customers products; do
  ./ingest.sh "$table" > "logs/$table.log" 2>&1 &     # start all three at once
done
wait                                                   # block until every one finishes
echo "all ingestions done"
```
(For better control, such as limiting to N at a time, use `xargs -P N` (file 05) or GNU `parallel`. For real dependency handling, use an orchestrator like Airflow.)

---

## 5. Surviving logout: nohup, screen, tmux

When you SSH into a server and start a long job, **closing the session kills it** (SIGHUP). Options:
```bash
nohup ./backfill.sh 2026-01-01 2026-03-31 > backfill.log 2>&1 &    # ignore SIGHUP, run in the background
tail -f backfill.log                                               # check on it later
```
```bash
tmux new -s backfill        # start a named terminal session
./backfill.sh ...           # run the job
# press Ctrl+B then D to DETACH; log out safely
tmux attach -t backfill     # later: reconnect and see the live output
tmux ls                     # list sessions
```
`tmux` (or `screen`) is the professional way to run long interactive work on remote servers. For anything recurring, use a scheduler (cron, file 12, or Airflow) instead.

---

## 6. System health checks

```bash
uptime                      # load average over 1/5/15 min (compare it to the CPU count: nproc)
nproc                       # number of CPU cores
free -h                     # (Linux) memory: total / used / available
df -h                       # disk space (file 03)
vmstat 1 5                  # CPU / memory / IO every second, 5 times
iostat -x 1                 # disk I/O (sysstat package)
lsof -p 12345               # files open by a process
lsof -i :8080               # which process is using port 8080
dmesg | tail                # kernel messages, e.g. "Out of memory: Killed process 4242 (java)"
```
**OOM killer:** when Linux runs out of memory, it kills the biggest process. That's often your Spark executor or Python script. If a job "just disappears", check `dmesg` or `journalctl -k` for "Killed process".

---

## 7. Services: systemd

Long-running daemons (Airflow scheduler, Kafka, databases) are managed by **systemd** on most modern distros:
```bash
systemctl status airflow-scheduler          # running? recent log lines
sudo systemctl start|stop|restart kafka
sudo systemctl enable postgresql            # start automatically on boot
journalctl -u airflow-scheduler -f          # follow the service's logs
journalctl -u airflow-scheduler --since "1 hour ago"
```
A minimal unit file (`/etc/systemd/system/my-consumer.service`):
```ini
[Unit]
Description=Orders Kafka consumer
After=network.target

[Service]
User=etl_user
WorkingDirectory=/opt/consumer
ExecStart=/opt/consumer/.venv/bin/python consumer.py
Restart=on-failure
EnvironmentFile=/etc/consumer.env

[Install]
WantedBy=multi-user.target
```
(In containers and Kubernetes, the platform restarts processes instead of systemd.)

---

## Common mistakes
1. `kill -9` as the first resort (no cleanup)
2. Long jobs started over SSH without `nohup` or `tmux` (killed on disconnect)
3. Background jobs whose output is never captured (always redirect it to a log file)
4. Starting unlimited parallel jobs (overloading the machine or the source system)
5. Not checking for OOM kills when a process vanishes

## Interview questions
1. What's a process? A PID?
2. SIGTERM vs SIGKILL?
3. How do you find and stop a runaway process?
4. How do you run a command in the background? Keep it running after logout?
5. What does the load average mean?
6. A Spark/Python job disappeared without an error. What would you check? *(OOM killer: `dmesg`, memory limits; container restarts.)*
7. What is systemd? How do you see a service's logs?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#08-processes-and-jobs))
1. Start `sleep 300` in the background, find its PID with `pgrep`, then stop it gracefully.
2. Run three `sleep` commands of 3, 2 and 1 seconds in parallel, and print "done" once all have finished. How long did it take?
3. Use `ps` to show the 5 processes using the most memory.
4. Which command shows which process is listening on port 5432?
5. Explain what happens to a running `nohup` job when you log out, and why.

**Next:** [09-environment-and-shell-config.md](09-environment-and-shell-config.md)
