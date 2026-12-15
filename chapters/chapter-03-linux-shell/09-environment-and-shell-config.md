# 09: Environment Variables & Shell Configuration

## What you'll learn
- Shell variables vs **environment** variables, and `export`
- `PATH`: how the shell finds commands
- Startup files: `.bashrc`, `.bash_profile`, `.zshrc`, `.profile`
- Aliases and functions for productivity
- `source` vs running a script
- Env vars in data engineering: config, secrets, Spark, Java, Python

---

## 1. Shell variables vs environment variables

```console
$ GREETING="hello"
$ echo $GREETING
hello
$ bash -c 'echo "child sees: [$GREETING]"'
child sees: []
$ export GREETING
$ bash -c 'echo "child sees: [$GREETING]"'
child sees: [hello]
$ RUN_DATE=2026-03-01 bash -c 'echo "run date: $RUN_DATE"'
run date: 2026-03-01
$ echo "after: [$RUN_DATE]"
after: []
```
| | Shell variable | Environment variable |
|---|---|---|
| Created by | `NAME=value` | `export NAME=value` |
| Visible to child processes (scripts, python, spark-submit) | ❌ | ✅ |

- **No spaces around `=`**: `NAME = value` runs a command called `NAME`.
- `VAR=value command` sets the variable **for that one command only**. That's handy for testing (`LOG_LEVEL=DEBUG ./etl.sh`).
- Env vars are always **strings**. Programs convert them as needed (Chapter 2, file 11).

```bash
env                      # all environment variables
printenv HOME            # one variable
echo "$HOME $USER $PWD $SHELL"
unset GREETING           # remove it
```

---

## 2. PATH: where commands come from

When you type `python3`, the shell searches the folders in `$PATH`, **from left to right**, and runs the first match:
```console
$ echo "$PATH" | tr ':' '\n' | head -3
...
$ command -v ls
...ls
```
```bash
export PATH="$HOME/.local/bin:$PATH"     # PREPEND your own bin folder (it wins over system versions)
which -a python3                         # every python3 on the PATH, in order
type python3                             # what will actually run
```
**"command not found"** means the program isn't installed, or its folder isn't in `PATH`.
**"Wrong version runs"** means another copy appears earlier in `PATH`. Check with `which -a`. (Activating a venv works by prepending `.venv/bin` to `PATH`.)

---

## 3. Startup files

| File | Read by | When |
|---|---|---|
| `~/.bashrc` | bash | Every **interactive** non-login shell (new terminal tabs on Linux) |
| `~/.bash_profile` / `~/.profile` | bash | **Login** shells (SSH sessions). Usually just runs `source ~/.bashrc` |
| `~/.zshrc` | zsh | Every interactive zsh (the macOS default) |
| `/etc/environment`, `/etc/profile` | System-wide | All users |

Typical `~/.bashrc` / `~/.zshrc` additions for a data engineer:
```bash
# PATH and tools
export PATH="$HOME/.local/bin:$PATH"
export EDITOR=vim

# Java/Spark (local development)
export JAVA_HOME="/usr/lib/jvm/java-17-openjdk-amd64"     # macOS: $(/usr/libexec/java_home -v 17)
export SPARK_HOME="/opt/spark"
export PATH="$SPARK_HOME/bin:$PATH"
export PYSPARK_PYTHON=python3

# Aliases
alias ll='ls -lah'
alias gs='git status'
alias k='kubectl'
alias dbx='databricks'

# History: bigger, with timestamps
export HISTSIZE=50000
export HISTTIMEFORMAT='%F %T '

# A function (more flexible than an alias)
mkcd() { mkdir -p "$1" && cd "$1"; }
csvhead() { head -n "${2:-5}" "$1" | column -t -s,; }   # pretty-print the first rows of a CSV
```
After editing, run `source ~/.bashrc` (or open a new terminal).

```console
$ csvhead() { head -n "${2:-5}" "$1" | column -t -s,; }
$ csvhead practice-data/products.csv 3
product_id product_name category price
1 Laptop Electronics 60000
2 Mouse Electronics 800
```
(`column -t` aligns the columns; the spacing is collapsed here.)

---

## 4. source vs running a script

```console
$ printf 'export STAGE=prod\n' > set_stage.sh
$ bash set_stage.sh; echo "after running: [$STAGE]"
after running: []
$ source set_stage.sh; echo "after sourcing: [$STAGE]"
after sourcing: [prod]
$ rm set_stage.sh
```
| | `bash script.sh` / `./script.sh` | `source script.sh` / `. script.sh` |
|---|---|---|
| Runs in | A **new child** shell | The **current** shell |
| Variable and `cd` changes | Lost when it ends | Kept |
| Use for | Normal scripts and jobs | Loading env files and functions (`source .env`, `source venv/bin/activate`) |

Loading a `.env` file into the current shell (for local development only):
```bash
set -a; source .env; set +a      # set -a auto-exports every variable defined while it's on
```

---

## 5. Env vars in data engineering

| Variable | Purpose |
|---|---|
| `JAVA_HOME`, `SPARK_HOME`, `HADOOP_CONF_DIR` | Where Java/Spark/Hadoop live and their config |
| `PYSPARK_PYTHON` | Which Python the Spark executors use |
| `AWS_PROFILE`, `AWS_REGION` | AWS CLI/SDK profile and region (avoid putting raw keys in env) |
| `AZURE_*`, `GOOGLE_APPLICATION_CREDENTIALS` | Azure / GCP auth configuration |
| `DATABRICKS_HOST`, `DATABRICKS_TOKEN` | Databricks CLI/SDK (prefer OAuth or profiles in `~/.databrickscfg`) |
| `AIRFLOW_HOME`, `AIRFLOW__CORE__…` | Airflow config (any config key can be set as an env var) |
| `TZ` | Time zone for a process (`TZ=UTC date`) |
| `LANG`, `LC_ALL` | Locale (affects sorting, encoding: `LC_ALL=C sort`) |
| Your own: `ENV`, `RUN_DATE`, `LOG_LEVEL` | Pipeline parameters |

```console
$ TZ=UTC date -u +%Z
UTC
```
**Secrets in env vars:** better than hard-coding them, but they can leak through `ps e`, crash dumps and `env` output in CI logs. Prefer secret managers, and never `echo` a secret.

---

## Common mistakes
1. Spaces around `=`
2. Forgetting `export`, so the child process doesn't see the variable
3. Editing `.bashrc` but expecting the change in the current shell (`source` it)
4. Putting slow commands in `.bashrc` (every new shell slows down)
5. Cron jobs not seeing your env vars: cron doesn't read `.bashrc` (file 12)
6. Committing `.env` files with secrets

## Interview questions
1. Shell variable vs environment variable?
2. What is `PATH`? How do you add a directory to it?
3. `.bashrc` vs `.bash_profile`?
4. What does `source` do, and how is it different from running a script?
5. Why might a script work in your terminal but fail in cron? *(Different environment and PATH; no .bashrc.)*
6. How do you set a variable for a single command?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#09-environment-and-shell-config))
1. Show that a non-exported variable isn't visible inside `bash -c`, and an exported one is.
2. Print every directory in your `PATH` on its own line, numbered.
3. Write an alias `logerr` that counts the ERROR lines in a file passed as an argument. (Hint: why does an alias not work well here? Use a function.)
4. Create an `.env` file with `ENV=dev` and `BATCH_SIZE=500`, load it into your shell, and print both values.

**Next:** [10-bash-scripting-basics.md](10-bash-scripting-basics.md)
