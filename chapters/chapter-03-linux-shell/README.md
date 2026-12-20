# Chapter 3: Linux & Shell Scripting (+ Advanced Git)

> Part of the [Additional Syllabus](../../ADDITIONAL_SYLLABUS.md) (topics not covered in the course).
> Previous: [Chapter 2: Python for Data Engineering](../chapter-02-python/README.md) · Next: [Chapter 4: Data Modeling & Warehousing](../chapter-04-data-modeling/README.md)
>
> **Before you start:** Finish Ch 1 and Ch 2. Needs a terminal with bash: macOS or Linux, or WSL on Windows.

## Why this chapter matters

- **Data platforms run on Linux.** Spark clusters (EMR, Dataproc, Databricks), Airflow workers, Kafka brokers, Docker containers and CI runners are all Linux machines. When something breaks, you'll be in a terminal.
- **Daily data engineering tasks are shell tasks:** checking whether a file landed, counting rows, finding the error in a 2 GB log, moving files to archive, copying data to S3, scheduling a job, SSH-ing into an edge node.
- **Interviewers ask about it:** "How do you find the top 10 IPs in a log?", "What does `chmod 755` mean?", "How do you run a job every day at 2 a.m.?", "Rebase vs merge?"
- **Experienced engineers are fast in the terminal.** A one-line `grep | awk | sort | uniq -c` answers a question that would take 20 lines of Python.

## How this chapter is organised

### Part 1: Linux fundamentals
| File | What you'll learn | Time |
|---|---|---|
| [01-why-linux-and-setup.md](01-why-linux-and-setup.md) | Linux and distros, shells (bash vs zsh), terminal setup on Mac/Windows, **GNU vs BSD differences** | 1 hr |
| [02-filesystem-and-navigation.md](02-filesystem-and-navigation.md) | Directory tree, paths, `pwd`, `cd`, `ls`, globbing, getting help | 2 hrs |
| [03-file-operations.md](03-file-operations.md) | `mkdir`, `cp`, `mv`, `rm` (safely!), links, `find`, `du`, `df` | 2 hrs |
| [04-viewing-files.md](04-viewing-files.md) | `cat`, `less`, `head`, `tail -f`, `wc`, `diff`, compressed files | 1 hr |
| [05-text-processing.md](05-text-processing.md) ⭐ | `grep`, `cut`, `sort`, `uniq`, `tr`, `sed`, `awk`, `xargs`, `jq` | 5 hrs |
| [06-pipes-and-redirection.md](06-pipes-and-redirection.md) ⭐ | stdin/stdout/stderr, `>`, `>>`, `2>&1`, pipes, `tee`, exit codes, `&&` / `\|\|` | 2 hrs |
| [07-permissions-and-users.md](07-permissions-and-users.md) | rwx, `chmod`, `chown`, `sudo`, users and groups | 2 hrs |
| [08-processes-and-jobs.md](08-processes-and-jobs.md) | `ps`, `top`, signals and `kill`, background jobs, `nohup`, systemd | 2 hrs |
| [09-environment-and-shell-config.md](09-environment-and-shell-config.md) | Env vars, `PATH`, `.bashrc`/`.zshrc`, aliases, `source` | 1 hr |

### Part 2: Shell scripting & operations
| File | What you'll learn | Time |
|---|---|---|
| [10-bash-scripting-basics.md](10-bash-scripting-basics.md) ⭐ | Variables, quoting, arguments, `if`/`test`, loops, functions, arrays | 4 hrs |
| [11-bash-scripting-production.md](11-bash-scripting-production.md) ⭐ | `set -euo pipefail`, `trap`, logging, `getopts`, locking, retries, ShellCheck | 4 hrs |
| [12-scheduling-with-cron.md](12-scheduling-with-cron.md) | crontab syntax, environment pitfalls, logs, cron vs Airflow | 1 hr |
| [13-networking-and-remote.md](13-networking-and-remote.md) | `ssh` and keys, `scp`, `rsync`, `curl`, ports, DNS, troubleshooting | 2 hrs |
| [14-archives-compression-disk.md](14-archives-compression-disk.md) | `tar`, `gzip`, `zip`, `split`, disk-full troubleshooting | 1 hr |

### Part 3: Data engineering tools
| File | What you'll learn | Time |
|---|---|---|
| [15-cloud-and-data-cli.md](15-cloud-and-data-cli.md) | AWS / Azure / GCP storage CLIs, Databricks CLI, `jq`, Docker basics | 3 hrs |
| [16-git-advanced.md](16-git-advanced.md) ⭐ | Branching, merge vs rebase, conflicts, stash, cherry-pick, reset vs revert, PR workflow | 4 hrs |
| [17-mini-project-shell-pipeline.md](17-mini-project-shell-pipeline.md) ⭐ | **A production-style file-ingestion script** with validation, locking, logging and tests ([project/](project/)) | 4 hrs |

### Part 4: Practice & interview
| File | What it is |
|---|---|
| [18-exercises.md](18-exercises.md) | 30 exercises (one-liners → scripts → Git) |
| [19-solutions.md](19-solutions.md) | Solutions to every exercise and "Try it yourself" question |
| [20-interview-questions.md](20-interview-questions.md) | 60 Linux / shell / Git interview questions with answers |
| [21-practice-plan-and-checklist.md](21-practice-plan-and-checklist.md) | 3-week plan, practice resources, checklist |

### Practice material
| Folder | Contents |
|---|---|
| [practice-data/](practice-data/) | `access.log` (web server log), `app.log` (pipeline log), `orders.csv` (messy), `customers.json`, `events.jsonl`, and a `landing/` folder of daily files for the mini project |
| [project/](project/) | `ingest.sh` plus a test script |

## How to read the examples
```console
$ grep -c ERROR practice-data/app.log
3
```
- Lines starting with **`$ `** are commands you type. **Don't type the `$`.**
- The lines underneath are the output.
- Lines starting with `> ` continue a multi-line command.
- **Run the examples from the `chapter-03-linux-shell/` folder.**
- All `console` examples were run and checked. Spacing in outputs like `wc` and `uniq -c` differs slightly between Linux and macOS; the content is the same.
- Commands that only work on Linux (or that depend on your machine) are shown in plain `bash` blocks.

## Learning path
```
01 Setup ─► 02 Navigation ─► 03 Files ─► 04 Viewing ─► 05 TEXT PROCESSING ⭐ ─► 06 Pipes ⭐
                                                                                    │
      ┌─────────────────────────────────────────────────────────────────────────────┘
      ▼
07 Permissions ─► 08 Processes ─► 09 Environment ─► 10 Bash basics ⭐ ─► 11 Production bash ⭐
                                                                                    │
      ┌─────────────────────────────────────────────────────────────────────────────┘
      ▼
12 Cron ─► 13 Networking ─► 14 Archives ─► 15 Cloud CLIs ─► 16 GIT ⭐ ─► 17 MINI PROJECT ⭐ ─► 18–21 Practice
```
