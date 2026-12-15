# 02: The Filesystem & Navigation

## What you'll learn
- The Linux directory tree, and what lives where
- Absolute vs relative paths, plus `~`, `.` and `..`
- `pwd`, `cd`, `ls` with its most useful options
- Hidden files
- Globbing (wildcards): `*`, `?`, `[...]`, `{a,b}`
- Spaces and special characters in names

---

## 1. Everything starts at `/`

Linux has **one tree** that starts at the root `/`. There are no drive letters like `C:\`. Disks, USB drives and network shares are **mounted** somewhere inside the tree.
```
/
├── home/            ← users' personal folders: /home/asha  (macOS: /Users/asha)
├── root/            ← the root (admin) user's home
├── etc/             ← system configuration files (/etc/hosts, /etc/crontab)
├── var/             ← variable data: logs (/var/log), spool, caches
│   └── log/         ← syslog, application logs
├── tmp/             ← temporary files (often cleared on reboot)
├── opt/             ← optional / third-party software (/opt/spark, /opt/airflow)
├── usr/             ← installed programs and libraries (/usr/bin, /usr/local/bin)
├── bin, sbin/       ← essential programs
├── mnt, media/      ← mount points for other disks
├── proc/            ← virtual files about processes and the kernel (/proc/cpuinfo)
└── dev/             ← devices (/dev/null: the "black hole")
```
**Data engineering locations you'll visit:** `/var/log/…` (service logs), `/opt/…` (Spark, Kafka, Airflow installs), `/tmp` (scratch space), `/etc/…` (configs), `/dbfs/` and `/Volumes/` on Databricks, `/mnt/…` (mounted cloud storage).

---

## 2. Paths

| Path | Meaning |
|---|---|
| `/home/asha/data/orders.csv` | **Absolute**: starts with `/`, the same from anywhere |
| `data/orders.csv` | **Relative**: from the **current directory** |
| `.` | The current directory |
| `..` | The parent directory |
| `~` | Your home directory (`/home/asha`) |
| `~/projects` | A folder inside your home |
| `-` | (with `cd`) the previous directory |

**In scripts and cron jobs, prefer absolute paths** (or build paths from the script's own location). The "current directory" in cron is your home, not the script's folder (file 12).

---

## 3. pwd, cd, ls

```console
$ cd practice-data
$ pwd
.../practice-data
$ ls
access.log
app.log
customers.csv
customers.json
events.jsonl
landing
orders.csv
products.csv
$ cd landing
$ ls
README.txt
orders_2026-03-01.csv
orders_2026-03-02.csv
orders_2026-03-03.csv
orders_2026-03-04.csv
$ cd ..
$ cd ..
```
(When the output goes to a terminal, `ls` prints names in columns. Piped or captured, it prints one name per line, as shown here.)

```bash
cd               # go home (same as cd ~)
cd -             # go back to the previous directory
cd /var/log      # absolute path
cd ../..         # up two levels
```

### ls options you'll use daily
| Command | Shows |
|---|---|
| `ls -l` | **Long format**: permissions, owner, size, modified time |
| `ls -la` | Long format + **hidden** files (names starting with `.`) |
| `ls -lh` | Human-readable sizes (`1.2K`, `340M`) |
| `ls -lt` | Sorted by modification time, newest first (**"did today's file arrive?"**) |
| `ls -ltr` | Oldest first: the newest file is at the bottom, next to your prompt |
| `ls -lS` | Sorted by size, largest first |
| `ls -R` | Recursive |
| `ls -1` | One name per line |
| `ls -d */` | Only directories |

```bash
$ ls -lh practice-data/
-rw-r--r--  1 asha  staff   1.8K Mar  1 10:15 access.log
drwxr-xr-x  7 asha  staff   224B Mar  1 10:15 landing
-rw-r--r--  1 asha  staff   452B Mar  1 10:15 orders.csv
#  │          │     │       │     │            └ name
#  │          │     │       │     └ last modified
#  │          │     │       └ size
#  │          │     └ group
#  │          └ owner
#  └ type + permissions (d = directory, - = file, l = link): file 07
```

### Hidden files
Files whose names start with `.` are hidden from plain `ls`: `.bashrc`, `.gitignore`, `.env`, `.git/`.
```console
$ ls -a practice-data/landing | head -3
.
..
README.txt
```

### tree (install with brew/apt)
```bash
tree -L 2 practice-data
```

---

## 4. Globbing (wildcards)

The **shell** expands wildcards into matching filenames **before** the command runs:
| Pattern | Matches |
|---|---|
| `*` | Any characters (not a leading `.`) |
| `?` | Exactly one character |
| `[abc]`, `[0-9]` | One character from the set or range |
| `{a,b,c}` | Brace expansion: generates each alternative (even if no file exists) |
| `**` | Any depth of folders (bash with `shopt -s globstar`; zsh by default) |

```console
$ ls practice-data/landing/orders_*.csv
practice-data/landing/orders_2026-03-01.csv
practice-data/landing/orders_2026-03-02.csv
practice-data/landing/orders_2026-03-03.csv
practice-data/landing/orders_2026-03-04.csv
$ ls practice-data/landing/orders_2026-03-0[13].csv
practice-data/landing/orders_2026-03-01.csv
practice-data/landing/orders_2026-03-03.csv
$ ls practice-data/*.{log,json}
practice-data/access.log
practice-data/app.log
practice-data/customers.json
$ echo report_{2026-03-01,2026-03-02}.csv
report_2026-03-01.csv report_2026-03-02.csv
$ echo {1..5}
1 2 3 4 5
```
Zero-padded ranges need **bash 4+ or zsh** (macOS's old bash 3.2 drops the padding):
```bash
echo part-{00..03}.json      # part-00.json part-01.json part-02.json part-03.json
```
Use `echo` to **preview** what a glob will match before using it with `rm` or `mv`.

**When nothing matches**, bash passes the pattern through literally (`ls *.parquet` → "No such file or directory: *.parquet"). zsh errors with "no matches found". In scripts, handle that case (file 11).

---

## 5. Spaces & special characters in names

```bash
cd My Documents          # ❌ cd receives TWO arguments: "My" and "Documents"
cd "My Documents"        # ✅ quotes
cd My\ Documents         # ✅ escape the space
```
**Naming rule for data files:** lowercase, no spaces, `_` or `-` as separators, ISO dates: `orders_2026-03-01.csv`. These names sort correctly and need no quoting.
```console
$ printf '%s\n' orders_2026-03-10.csv orders_2026-03-02.csv orders_2026-02-28.csv | sort
orders_2026-02-28.csv
orders_2026-03-02.csv
orders_2026-03-10.csv
```
(ISO dates `YYYY-MM-DD` sort chronologically as plain text; `01-03-2026` style dates don't.)

---

## Common mistakes
1. Relative paths in cron or scheduled scripts
2. Forgetting to quote paths that contain spaces
3. Running `rm *` in the wrong directory (always check `pwd` first)
4. Assuming a glob matched something when nothing matched
5. Date formats in file names that don't sort (`01-03-2026`)

## Interview questions
1. Absolute vs relative path?
2. What are `.`, `..` and `~`?
3. Where are logs and configuration files usually stored on Linux?
4. How do you list files sorted by modification time, including hidden files?
5. Who expands `*`: the shell or the command?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#02-filesystem-and-navigation))
1. From the chapter folder, list only the `.csv` files in `practice-data/landing/`, newest first.
2. Use brace expansion to print the file names `orders_2026-03-01.csv` … `orders_2026-03-07.csv` (hint: `{01..07}`).
3. Which landing files match `orders_2026-03-0[2-4].csv`? Predict, then check with `ls`.
4. Explain what `cd -` and `cd` (with no argument) do.

**Next:** [03-file-operations.md](03-file-operations.md)
