# 21: 3-Week Practice Plan & Completion Checklist

## Daily routine (about 1–1.5 hours alongside the course)
| Time | Activity |
|---|---|
| 40 min | One topic file: run every example and change it |
| 20 min | Its "Try it yourself" questions |
| 15 min | 2–3 one-liner exercises, or a terminal challenge (below) |
| Always | **Use the terminal for everyday tasks** (moving files, Git, checking logs) instead of the GUI. Speed comes from daily use |

## 3-week plan
| Week | Files | Practice | Milestone |
|---|---|---|---|
| 1 | 01 Setup, 02 Navigation, 03 Files, 04 Viewing, **05 Text processing**, 06 Pipes | Exercises O1–O12; OverTheWire Bandit levels 0–10 | You can answer "top N", "count", "find" questions on any log in one pipeline |
| 2 | 07 Permissions, 08 Processes, 09 Environment, **10–11 Scripting**, 12 Cron | Exercises S1–S10; ShellCheck every script | Your own strict-mode script with options, logging, trap and a lock |
| 3 | 13 Networking, 14 Archives, 15 Cloud CLIs, **16 Git**, **17 Mini project**, 20 Interview Q | G1–G4, T1–T4; 2 project extensions; set up the free AWS/Azure/GCP Cloud Shell | Mini project + tests in your GitHub repo; Git conflict and rebase practised |

## Practice resources
| Resource | Good for |
|---|---|
| **OverTheWire: Bandit** (overthewire.org/wargames/bandit) | A free game that teaches Linux commands level by level over SSH: excellent for week 1 |
| **Linux Journey** (linuxjourney.com) | Beginner-friendly Linux lessons |
| **explainshell.com** | Paste any command and see what every part does |
| **ShellCheck** (shellcheck.net / the VS Code extension) | Find bugs in your scripts |
| **crontab.guru** | Check cron expressions |
| **Learn Git Branching** (learngitbranching.js.org) | A visual, interactive Git game: merge, rebase, cherry-pick |
| **HackerRank: Linux Shell** track | Text-processing challenges (grep, sed, awk) |
| **Cloud Shells** (AWS / Azure / GCP) | A real Linux with the cloud CLIs, free, in the browser |
| `man` pages + `tldr` | Quick reference |

### Terminal challenges (try them with no hints)
1. Find the 5 largest files in your home folder.
2. Count how many Python files in a repo use `spark.read`.
3. Show all lines in `access.log` from the minute 10:02.
4. Write a one-liner that prints `OK` if every landing CSV has the expected header.
5. Rebase a feature branch on main, with a conflict, and finish the rebase.

## Chapter 3 completion checklist

### Linux basics
- [ ] I can navigate, list (sorted by time and size), and use globs safely
- [ ] I create, copy, move, link and delete files confidently, with safe-deletion habits
- [ ] I use `find` with name/size/time filters and `-exec`
- [ ] I check disk usage (`df`, `du`) and can troubleshoot a full disk
- [ ] I inspect files with `head`, `tail -f`, `less`, `wc`, `file`, `cat -v`, `diff` and `comm`

### Text processing
- [ ] `grep` with regex, counts, context and recursion
- [ ] `cut`, `sort` (with `-k`, `-n`, `-t`), `uniq -c`, the top-N pipeline
- [ ] `sed` substitutions and line selection, knowing the GNU/BSD `-i` difference
- [ ] `awk` filters, computed columns, sums, group-bys, the dedupe idiom and joins
- [ ] `xargs` and `jq`

### Shell & processes
- [ ] Redirection, `2>&1`, pipes, `tee`, exit codes, `&&`/`||`, pipefail
- [ ] Permissions (`chmod` numeric and symbolic, `chown`), and why I never use 777
- [ ] Processes: `ps`, `top`, signals, background jobs, `nohup`/`tmux`, OOM symptoms
- [ ] Env vars, PATH, startup files, `source`

### Scripting & operations
- [ ] Scripts with quoting, arguments, conditions, loops, functions and arrays
- [ ] Strict mode, trap, logging, getopts, locking, retries, dry-run, idempotency
- [ ] ShellCheck runs clean on my scripts
- [ ] Cron syntax and the cron-environment pitfalls; when to use an orchestrator instead
- [ ] SSH keys and config, tunnels, rsync, curl with `--fail`, network troubleshooting
- [ ] tar/gzip, splitting files, checksums, logrotate

### Data engineering tools & Git
- [ ] S3 / ADLS / GCS copy and sync commands; the Databricks CLI; Docker basics
- [ ] Git: branches, merge vs rebase, conflicts, reset vs revert, stash, cherry-pick, `.gitignore`, the PR workflow
- [ ] Ran the mini project and its 28 tests; implemented at least 2 extensions

### Practice
- [ ] All "Try it yourself" questions done
- [ ] All 30 exercises done
- [ ] Bandit levels 0–15
- [ ] All 60 interview questions answered aloud

---

**Next chapter:** [Chapter 4: Data Modeling & Warehousing](../chapter-04-data-modeling/README.md)
