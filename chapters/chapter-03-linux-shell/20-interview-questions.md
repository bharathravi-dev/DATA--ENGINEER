# 20: Linux, Shell & Git Interview Questions (with answers)

---

## A. Linux fundamentals

**1. Kernel vs shell vs terminal?**
The kernel manages the hardware, processes, memory and files. The shell (bash/zsh) interprets your commands and runs programs. The terminal is the window app that hosts the shell.

**2. Absolute vs relative path?**
An absolute path starts at `/` and works from anywhere. A relative path is resolved from the current directory. Scripts and cron jobs should use absolute paths, or build paths from the script's own location.

**3. What lives in /etc, /var/log, /tmp, /opt, /home?**
Config files; logs; temporary files; third-party software (Spark, Airflow); user home directories.

**4. How do you find files bigger than 1 GB modified in the last day?**
`find /data -type f -size +1G -mtime -1`

**5. Hard link vs symbolic link?**
A hard link is another name for the same data (it survives deletion of the original name, but can't cross filesystems or point to directories). A symlink is a pointer to a path (it breaks if the target is deleted, works across filesystems and to directories, and is used for `current → release` switches).

**6. How do you check disk space, and find what's using it?**
`df -h` (per filesystem; `df -i` for inodes), then `du -sh * | sort -h` / `du -xh --max-depth=1 /path` to drill down.

**7. Why might deleting a large log file not free any space?**
A running process still has it open. The space is freed only when the process closes it. Find it with `lsof +L1`, then restart the process, or truncate the file (`: > file`) instead of deleting it.

**8. What does `chmod 755` mean? `644`? `600`?**
755 = rwxr-xr-x (scripts, directories). 644 = rw-r--r-- (normal files). 600 = rw------- (secrets, SSH private keys).

**9. What do r/w/x mean on a directory?**
r = list names, w = create/delete/rename entries inside it, x = enter it and access the entries. Deleting a file needs `w` on its directory.

**10. Why shouldn't you run pipelines as root?**
Least privilege: a bug or compromise can damage the whole system, and files end up owned by root so other services can't use them. Use dedicated service users.

## B. Text processing

**11. Find the top 10 IP addresses in an access log.**
`awk '{print $1}' access.log | sort | uniq -c | sort -rn | head -10`

**12. Why does `uniq` need sorted input?**
It only collapses **adjacent** duplicate lines.

**13. Count the HTTP 5xx responses.**
`awk '$9 >= 500 && $9 < 600' access.log | wc -l` (or `grep -Ec '" 5[0-9]{2} '`).

**14. Print the 3rd column of a CSV, skipping the header.**
`awk -F, 'NR > 1 {print $3}' f.csv` (or `tail -n +2 f.csv | cut -d, -f3`). Neither handles quoted commas; use csvkit, DuckDB or Python for that.

**15. Sum a column.**
`awk -F, 'NR > 1 {s += $4} END {print s}' f.csv`

**16. Remove duplicate lines while preserving order.**
`awk '!seen[$0]++' file`

**17. Replace text in a file; what's different on macOS?**
GNU: `sed -i 's/old/new/g' f`. BSD/macOS: `sed -i '' 's/old/new/g' f`. Portable: `sed -i.bak …`, or write a new file and `mv` it.

**18. `grep -v`, `-c`, `-o`, `-E`, `-F`, `-w`?**
Invert the match / count / print only the match / extended regex / fixed string / whole word.

**19. Lines in file A that aren't in file B?**
`comm -23 <(sort A) <(sort B)` or `grep -vxFf B A`.

**20. How do you query JSON in the shell?**
`jq`: `jq -r '.items[] | select(.status=="ACTIVE") | .id'`. For JSONL with bad lines: `jq -R 'fromjson?'`.

## C. Pipes, processes, environment

**21. What are stdin, stdout and stderr?**
File descriptors 0, 1 and 2: input, normal output, errors.

**22. What does `cmd > out.log 2>&1` do? Why does the order matter?**
stdout goes to the file, then stderr is duplicated onto stdout, so both land in the file. `2>&1 > file` would leave stderr on the terminal.

**23. What is an exit code? How do you check it?**
0 means success; non-zero means failure. Check it with `$?`. Schedulers use exit codes to decide success or failure.

**24. What does `set -o pipefail` do?**
It makes a pipeline fail if any command in it fails, not just the last one.

**25. `&&` vs `||` vs `;`?**
Run the next command on success / on failure / always.

**26. SIGTERM vs SIGKILL?**
SIGTERM (15) asks the process to stop, so it can clean up. SIGKILL (9) kills it immediately, with no cleanup. Try TERM first. Exit codes 143/137 mean the process was killed by TERM/KILL (137 is common for memory kills).

**27. How do you keep a job running after you log out?**
`nohup cmd > log 2>&1 &`, or run it inside `tmux`/`screen`. For recurring jobs, use a scheduler.

**28. Shell variable vs environment variable?**
Environment variables (`export`) are inherited by child processes; plain shell variables aren't.

**29. What is PATH?**
The ordered list of directories the shell searches for commands. Prepend a directory to give it priority.

**30. `source script.sh` vs `./script.sh`?**
`source` runs it in the current shell (its variables and `cd` persist). `./script.sh` runs in a child process.

**31. How do you see which process is using a port?**
`lsof -i :8080`, or `ss -ltnp` on Linux.

**32. A job vanished without an error. What do you check?**
Out-of-memory kills (`dmesg`, `journalctl -k`, exit code 137), container restarts, disk full, a scheduler timeout.

## D. Shell scripting

**33. What does the shebang do?**
It tells the OS which interpreter runs the file: `#!/usr/bin/env bash`.

**34. Why quote variables?**
Unquoted variables get split on spaces and expanded as globs: `rm $f` with `f="my file.csv"` deletes `my` and `file.csv`. Always write `"$var"`.

**35. `$@` vs `$*`?**
`"$@"` keeps each argument separate (use it to forward arguments); `"$*"` joins them into one string.

**36. `[ ]` vs `[[ ]]` vs `(( ))`?**
`[ ]` is POSIX `test` (needs careful quoting). `[[ ]]` is the safer bash version (pattern and regex matching, `&&`/`||`). `(( ))` is for arithmetic comparisons.

**37. How do you read a file line by line?**
`while IFS= read -r line; do …; done < file` (not `for line in $(cat file)`).

**38. What does `set -euo pipefail` do? What are the gotchas?**
It exits on errors, on unset variables, and on failures inside pipelines. Gotchas: `grep` returning 1 for "no match", `(( x++ ))` when x is 0, and functions called inside `if` (where `-e` is suspended).

**39. How do you clean up temp files even if a script fails?**
`tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT`

**40. How do you prevent two copies of a script running at once?**
A lock: `flock -n /var/lock/x.lock` (Linux) or `mkdir lockdir` (atomic, portable), released in a `trap`.

**41. How do you parse options in bash?**
`getopts` for short options; a `while [[ $# -gt 0 ]]; case "$1" … shift` loop for long options.

**42. How do you make a script idempotent?**
`mkdir -p`; write to a temp file then `mv`; overwrite per-date partitions instead of appending; move processed inputs to an archive; check before you act.

**43. How do you get the directory a script lives in?**
`SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"`

**44. When would you use Python instead of bash?**
Complex logic, data parsing, JSON/APIs, dates, decimals, anything over ~100 lines, or code that needs unit tests.

## E. Scheduling & networking

**45. Explain the cron fields. Write "weekdays at 06:30".**
minute hour day-of-month month day-of-week → `30 6 * * 1-5`.

**46. A script works manually but fails in cron. Why?**
cron has a minimal environment (PATH, no `.bashrc` variables), uses `/bin/sh`, runs in your home directory, may use a different time zone, has `%` escaping issues, and no interactive credentials.

**47. cron vs Airflow?**
cron runs independent time-based commands on one machine. Airflow adds dependencies, retries, backfills, monitoring, alerting and distributed execution: use it for data pipelines.

**48. How does SSH key authentication work?**
The server stores your public key in `authorized_keys`; your client proves it holds the matching private key; the private key never leaves your machine (and must be mode 600).

**49. How do you reach a web UI on a private cluster?**
An SSH tunnel: `ssh -L 18080:localhost:18080 cluster`, then open `localhost:18080`.

**50. scp vs rsync?**
rsync only transfers the differences, can resume and mirror (`--delete`), and preserves attributes. Use it for big or repeated transfers.

**51. A pipeline can't connect to a database. How do you troubleshoot?**
DNS (`nslookup`), port reachability (`nc -zv host 5432`): refused means the service is down or on another port; a timeout means a firewall or security group. Then credentials, TLS and recent changes.

**52. Why use `curl --fail` in scripts?**
Without it, curl exits 0 on HTTP 404/500, so an error page gets saved as data.

## F. Git

**53. Working tree vs staging area vs repository?**
Your files → what's queued for the next commit (`git add`) → committed history.

**54. Merge vs rebase?**
Merge keeps the true history, with merge commits (safe for shared branches). Rebase replays commits to make a linear history, but rewrites their hashes: **never rebase shared branches**.

**55. How do you resolve a merge conflict?**
Edit the files between the `<<<<<<<`, `=======` and `>>>>>>>` markers to the correct content, delete the markers, `git add`, then commit (or `rebase --continue`). `--abort` backs out.

**56. `reset --soft` / `--mixed` / `--hard`?**
Move the branch back, keeping the changes staged / keeping them unstaged / discarding them.

**57. How do you undo a pushed commit?**
`git revert <hash>` (a new commit that inverts it). Don't reset and force-push shared branches.

**58. `git fetch` vs `git pull`?**
fetch downloads remote commits without touching your files; pull = fetch + merge (or rebase with `--rebase`).

**59. You committed a secret. What do you do?**
**Rotate it immediately**, then remove it from history (`git filter-repo`) if needed, and add prevention: `.gitignore`, pre-commit secret scanning.

**60. Describe your branching and PR workflow.**
Short-lived feature branches from main → small commits → push → PR with CI (lint, tests) → review → squash-merge → automatic deployment. (Or GitFlow / environment branches, depending on the team.)

---

## Rapid-fire practical questions (you should answer each in seconds)
| Question | Answer |
|---|---|
| Show the last 50 lines of a log and keep watching | `tail -n 50 -f app.log` |
| Count the rows in a CSV, excluding the header | `tail -n +2 f.csv \| wc -l` |
| Every file containing "TODO" under src/ | `grep -rl TODO src/` |
| The size of a folder | `du -sh folder` |
| Kill the process on port 8080 | `kill $(lsof -t -i :8080)` |
| Make a script executable | `chmod +x s.sh` |
| Run a job every 15 minutes | `*/15 * * * *` |
| Extract a .tar.gz | `tar -xzf f.tar.gz` |
| Find and replace across files | `grep -rl old . \| xargs sed -i 's/old/new/g'` (GNU) |
| Show the commit history graph | `git log --oneline --graph --all` |
| Discard local changes to one file | `git restore file` |
| Which commit introduced a line? | `git blame -L n,n file` (or `git log -S 'text'`) |

---

**Next:** [21: 3-Week Practice Plan & Completion Checklist](21-practice-plan-and-checklist.md)
