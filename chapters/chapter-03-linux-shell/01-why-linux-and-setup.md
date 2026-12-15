# 01: Why Linux & Setting Up Your Terminal

## What you'll learn
- What Linux, a distribution, the kernel and a shell are
- Where you'll meet Linux as a data engineer
- Setting up a terminal on macOS, Windows (WSL) and in the cloud
- bash vs zsh vs sh
- ⚠️ GNU (Linux) vs BSD (macOS) command differences: a common source of "it worked on my laptop"
- Getting help: `man`, `--help`, `tldr`

---

## 1. Linux in one picture

```
 ┌──────────────────────────────────────────────┐
 │  You type:  grep ERROR app.log | wc -l        │   ← commands / scripts
 ├──────────────────────────────────────────────┤
 │  SHELL (bash, zsh): reads commands, runs      │   ← the program you talk to
 │  programs, connects pipes, expands * and $VAR │
 ├──────────────────────────────────────────────┤
 │  PROGRAMS: grep, wc, python, spark-submit…    │   ← utilities (GNU coreutils etc.)
 ├──────────────────────────────────────────────┤
 │  KERNEL (Linux): files, processes, memory,    │   ← talks to the hardware
 │  network, permissions                         │
 ├──────────────────────────────────────────────┤
 │  HARDWARE: CPU, RAM, disk, network            │
 └──────────────────────────────────────────────┘
```
| Term | Meaning |
|---|---|
| **Linux** | The kernel. In everyday use it means the whole operating system built around it |
| **Distribution (distro)** | Kernel + tools + a package manager: Ubuntu, Debian, Amazon Linux, RHEL/Rocky, Alpine (tiny; common in Docker) |
| **Shell** | A command interpreter: bash (the Linux default), zsh (the macOS default), sh (minimal POSIX) |
| **Terminal** | The window app that runs a shell (Terminal.app, iTerm2, Windows Terminal, the VS Code terminal) |
| **Package manager** | Installs software: `apt` (Ubuntu/Debian), `yum`/`dnf` (Amazon Linux/RHEL), `apk` (Alpine), `brew` (macOS) |

**Unix philosophy:** small programs that do one thing well, connected with pipes. `grep` finds, `sort` sorts, `uniq` counts, and together they answer complex questions.

---

## 2. Where data engineers use Linux

| Place | What you do there |
|---|---|
| **Spark clusters** (EMR, Dataproc, HDInsight) | SSH to the master or edge node, `spark-submit`, check YARN logs, `hdfs dfs -ls` |
| **Databricks** | The web terminal, `%sh` cells (`%sh ls /dbfs/...`), cluster init scripts (bash!) |
| **Airflow / orchestration servers** | Check scheduler logs, restart services, debug DAG imports |
| **Docker containers / Kubernetes pods** | `docker exec -it … bash`, `kubectl exec`, Dockerfiles (`RUN apt-get …`) |
| **CI/CD runners** (GitHub Actions, Azure DevOps) | YAML steps that are shell commands |
| **Kafka brokers, databases, VMs** | Disk checks, process monitoring, config files |
| **Your laptop** | Git, Python venvs, the cloud CLIs (`aws`, `az`, `gcloud`, `databricks`) |

---

## 3. Setting up a terminal

### macOS
- The built-in **Terminal** app, or **iTerm2**. The default shell is **zsh**.
- Install Homebrew (brew.sh), then the useful tools:
```bash
brew install coreutils gnu-sed gawk grep findutils   # GNU versions (as gsed, gawk, ggrep…), to match Linux servers
brew install bash jq tree shellcheck htop wget       # modern bash 5, JSON tool, linter…
```

### Windows
- Install **WSL2** (Windows Subsystem for Linux): open PowerShell as administrator → `wsl --install` → restart → you get a real Ubuntu.
- Use **Windows Terminal** and VS Code with the "WSL" extension.
- Avoid Git Bash or Cygwin for serious work. WSL is the real thing.

### Cloud / browser (no install)
- AWS CloudShell, Azure Cloud Shell, Google Cloud Shell: free Linux shells in the browser, with the cloud CLIs preinstalled.
- Databricks: web terminal / `%sh` cells.
- Docker: `docker run -it --rm ubuntu:24.04 bash` gives a throwaway Ubuntu shell.

---

## 4. bash vs zsh vs sh

| | bash | zsh | sh (POSIX) |
|---|---|---|---|
| Default on | Most Linux servers, Docker images (Debian/Ubuntu) | macOS (since 2019) | Alpine (`ash`), minimal systems |
| For scripts | ✅ **The standard for automation** | Rarely | Maximum portability |
| Interactive niceties | Good | Better (themes, plugins, oh-my-zsh) | Basic |

- Most commands work the same in all of them. The differences show up in **scripting** syntax.
- **Write scripts in bash**, with `#!/usr/bin/env bash` at the top (file 10), even if your laptop uses zsh interactively.
- ⚠️ **macOS ships an old bash 3.2** (from 2007, for licensing reasons). It lacks features like associative arrays and `mapfile`. Install bash 5 with Homebrew to practise modern bash. Linux servers have bash 5.
```console
$ echo "$0 is my shell"
...is my shell
```

---

## 5. ⚠️ GNU (Linux) vs BSD (macOS) differences

macOS uses BSD versions of the core utilities; Linux uses GNU versions. **Most options are the same, but some aren't**, and a script that works on your Mac can fail on the server (or the other way round).

| Task | Linux (GNU) | macOS (BSD) | Portable choice |
|---|---|---|---|
| Edit a file in place | `sed -i 's/a/b/' f` | `sed -i '' 's/a/b/' f` | `sed 's/a/b/' f > tmp && mv tmp f` |
| Yesterday's date | `date -d yesterday +%F` | `date -v-1d +%F` | Use Python, or GNU `gdate` on a Mac |
| Parse a date string | `date -d "2026-03-01" +%s` | `date -j -f %Y-%m-%d 2026-03-01 +%s` | Python |
| File size / modified time | `stat -c '%s %y' f` | `stat -f '%z %Sm' f` | `wc -c < f`, `ls -l` |
| Perl-style regex | `grep -P '\d+'` | ❌ (not in BSD grep) | `grep -E '[0-9]+'` |
| Checksums | `md5sum f`, `sha256sum f` | `md5 f`, `shasum -a 256 f` | `openssl dgst -sha256 f` |
| Resolve a full path | `readlink -f f` | `realpath f` (newer macOS) | `cd "$(dirname f)" && pwd` |
| Output padding of `wc` / `uniq -c` | narrow | wide | Doesn't matter in pipelines |
| File locking | `flock` | ❌ | `mkdir lockdir` (atomic) |

**Rule for this chapter:** examples in `console` blocks use options that work on both. Linux-only features are marked. When you write scripts for servers, test them on Linux (WSL, Docker, Cloud Shell, or the server itself).

---

## 6. Getting help

```bash
man grep            # the full manual (q to quit, /word to search, n for the next match)
grep --help         # a quick summary (GNU tools)
help cd             # help for shell builtins (bash)
type cd             # is it a builtin, alias, function or program?
which python3       # where a program lives
tldr tar            # community cheat-sheet examples (brew/apt install tldr)
```
```console
$ type cd
cd is a shell builtin
$ type ls
ls is ...
```
**Tip:** `man` pages can be dense. Read the SYNOPSIS and the EXAMPLES section first. Websites like explainshell.com break down a full command line piece by piece.

---

## 7. Terminal productivity shortcuts

| Shortcut | Does |
|---|---|
| `Tab` | Autocomplete commands and paths (press twice to list the options) |
| `↑` / `↓` | Previous / next command |
| `Ctrl+R` | **Search command history** (type part of an old command) |
| `Ctrl+C` | Stop the running command |
| `Ctrl+D` | End of input / exit the shell |
| `Ctrl+L` | Clear the screen (or `clear`) |
| `Ctrl+A` / `Ctrl+E` | Jump to the start / end of the line |
| `Ctrl+U` / `Ctrl+K` | Delete to the start / end of the line |
| `Ctrl+W` | Delete the previous word |
| `!!` | Repeat the last command (`sudo !!`) |
| `!$` | The last argument of the previous command (`mkdir new && cd !$`) |
| `history` | Show the history; `!123` reruns entry 123 |

---

## Common mistakes
1. Writing scripts on a Mac with BSD-only or GNU-only options and assuming they'll run on Linux
2. Using zsh-specific syntax in scripts meant for bash
3. Not reading the error message (it usually says exactly what's wrong)
4. Typing the `$` prompt character from examples

## Interview questions
1. What's the difference between the kernel, the shell and the terminal?
2. Name a few Linux distributions. Which one is common in Docker images, and why? *(Alpine: tiny; Debian-slim / Ubuntu: compatibility.)*
3. Why are scripts usually written in bash rather than zsh?
4. How would you get a Linux environment on Windows?
5. What is the Unix philosophy?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#01-why-linux-and-setup))
1. Find out which shell you're using and its version (`echo $SHELL`, `bash --version`).
2. Use `type` to check whether `echo`, `pwd`, `python3` and `ll` are builtins, programs or aliases on your machine.
3. Open the manual for `sort` and find the option that sorts numerically, and the one that reverses the order.
4. Use `Ctrl+R` to find a command you ran earlier today.

**Next:** [02-filesystem-and-navigation.md](02-filesystem-and-navigation.md)
