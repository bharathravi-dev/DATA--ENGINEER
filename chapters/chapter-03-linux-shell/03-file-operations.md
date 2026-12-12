# 03: File Operations

> Run from the chapter folder. These examples create a scratch folder `work/` so `practice-data/` stays untouched.

## What you'll learn
- Creating files and folders: `touch`, `mkdir -p`
- Copying, moving and renaming: `cp`, `mv` (and the "landing → archive" pattern)
- Deleting **safely**: `rm`, `rm -r`, and the habits that prevent disasters
- Symbolic and hard links
- `find`: search by name, type, size and age, then act on the results
- Disk usage: `du` and `df`

---

## 1. Creating

```console
$ mkdir -p work/landing work/archive work/error
$ touch work/landing/empty.csv
$ ls work
archive
error
landing
$ mkdir -p work/lake/orders/dt=2026-03-01
$ ls work/lake/orders
dt=2026-03-01
```
- `mkdir -p` creates parent folders as needed, and **doesn't fail if the folder already exists**. That makes it safe to rerun, which is ideal for scripts.
- `touch file` creates an empty file, or updates the modified time of an existing one. It's also used to create `_SUCCESS` / `.done` marker files.

---

## 2. Copying

```console
$ cp practice-data/orders.csv work/
$ cp practice-data/landing/orders_2026-03-0*.csv work/landing/
$ ls work/landing
empty.csv
orders_2026-03-01.csv
orders_2026-03-02.csv
orders_2026-03-03.csv
orders_2026-03-04.csv
$ cp -r practice-data/landing work/landing_backup
$ ls work/landing_backup | wc -l
5
```
| Option | Meaning |
|---|---|
| `cp -r src dst` | Copy a directory recursively |
| `cp -p` | Keep timestamps and permissions |
| `cp -i` | Ask before overwriting |
| `cp -n` | Never overwrite |
| `cp -v` | Show what's being copied |

⚠️ `cp a b` silently **overwrites** `b` if it exists.

For large or remote copies and syncs, use **`rsync`** (file 13). It copies only the differences and can resume.

---

## 3. Moving & renaming

`mv` does both. Within the same filesystem it's **instant and atomic**: it only changes the directory entry, without copying any data.
```console
$ mv work/landing/orders_2026-03-01.csv work/archive/
$ mv work/landing/empty.csv work/landing/empty_renamed.csv
$ ls work/archive
orders_2026-03-01.csv
```
**The landing → archive pattern** (used in the mini project):
```
landing/   ← a source system drops new files here
   │ process each file
   ├── success → archive/YYYY-MM-DD/  (keep for audit / reprocessing)
   └── failure → error/               (someone investigates)
```
**Why move instead of delete?** You can reprocess from the archive if a bug is found later, and the landing folder only ever contains unprocessed files, so reruns are safe.

**Atomic publish trick:** write the output to `file.tmp`, then `mv file.tmp file`. Readers never see a half-written file, because `mv` within one filesystem is atomic.

---

## 4. Deleting: ⚠️ there is no recycle bin

```console
$ rm work/landing/empty_renamed.csv
$ rm -r work/landing_backup
$ ls work
archive
error
lake
landing
orders.csv
```
| Command | Does |
|---|---|
| `rm file` | Delete a file |
| `rm -r dir` | Delete a directory and everything in it |
| `rm -i file` | Ask for confirmation |
| `rm -f file` | Force: no errors if missing, no prompts |
| `rmdir dir` | Delete an **empty** directory only (safe) |

### Safety habits (these prevent disasters)
1. **Check where you are** with `pwd` before `rm -r`.
2. **Preview with `ls` or `echo` first:** run `ls work/tmp/*.csv`, and only then `rm work/tmp/*.csv`.
3. **Never** run `rm -rf $DIR/` with a variable that might be empty. If `DIR` is empty, that becomes `rm -rf /`. In scripts, write `rm -rf "${DIR:?DIR is not set}/"`, which aborts when DIR is empty or unset (file 11).
4. Prefer **moving to an archive or trash folder** over deleting in pipelines.
5. On cloud storage, use versioning or soft delete (S3 versioning, ADLS soft delete), plus Delta time travel.

---

## 5. Links

```console
$ ln -s ../practice-data/orders.csv work/latest_orders.csv
$ head -2 work/latest_orders.csv
order_id,customer_id,order_date,amount,status
1,1,2026-01-05,60800,DELIVERED
$ readlink work/latest_orders.csv
../practice-data/orders.csv
```
| | Symbolic link (`ln -s`) | Hard link (`ln`) |
|---|---|---|
| What it is | A pointer to a **path** (like a shortcut) | Another name for the **same data** |
| If the target is deleted | It breaks (dangling) | The data survives until every name is deleted |
| Across filesystems / to folders | ✅ | ❌ |
| Typical use | `current → releases/2026-03-01/`, `/opt/spark → /opt/spark-3.5.1` | Rare in data engineering |

**Deployment pattern:** deploy new code to `releases/v42/`, then switch the `current` symlink to point at it. A rollback just repoints the link.

---

## 6. ⭐ find: search the filesystem

```
find <where> <tests> <action>
```
```console
$ find practice-data -name "*.csv" | sort
practice-data/customers.csv
practice-data/landing/orders_2026-03-01.csv
practice-data/landing/orders_2026-03-02.csv
practice-data/landing/orders_2026-03-03.csv
practice-data/landing/orders_2026-03-04.csv
practice-data/orders.csv
practice-data/products.csv
$ find practice-data -type d
practice-data
practice-data/landing
$ find practice-data -name "*.log" -size +1k | sort
practice-data/access.log
practice-data/app.log
$ find practice-data/landing -name "orders_*" ! -name "*03-02*" | wc -l
3
```
| Test | Meaning |
|---|---|
| `-name "*.csv"` / `-iname` | Name pattern (quote it, so the shell doesn't expand it first!) / case-insensitive |
| `-type f` / `-type d` / `-type l` | File / directory / symlink |
| `-size +100M` / `-size -1k` | Larger than 100 MB / smaller than 1 KB |
| `-mtime -1` / `-mtime +30` | Modified less than 1 day ago / more than 30 days ago |
| `-mmin -60` | Modified in the last 60 minutes |
| `-empty` | Empty files or directories |
| `-newer ref` | Modified more recently than `ref` |
| `-maxdepth 1` | Don't go deeper (put it first) |
| `-path "*/landing/*"` | Match the full path |
| `!` / `-o` | NOT / OR |

### Acting on the results
```console
$ find practice-data/landing -name "*.csv" -empty
$ find practice-data/landing -name "*.csv" -exec wc -l {} \; | sort -k2
6 practice-data/landing/orders_2026-03-01.csv
1 practice-data/landing/orders_2026-03-02.csv
3 practice-data/landing/orders_2026-03-03.csv
4 practice-data/landing/orders_2026-03-04.csv
```
(No output from `-empty`: the "empty" 03-02 file still has a header line, so it isn't 0 bytes. Content checks need tools like `wc -l`: file 04.)

**Common data engineering uses:**
```bash
find /data/landing -name "*.csv" -mmin -60                    # files that arrived in the last hour
find /var/log/myapp -name "*.log" -mtime +30 -delete          # housekeeping: delete logs older than 30 days (⚠️ test without -delete first)
find /data -type f -size +1G -exec ls -lh {} \;               # find huge files
find . -name "*.py" -exec grep -l "spark.read" {} +           # which scripts read with Spark ({} + batches the files)
find /data/out -name "_SUCCESS" -mtime -1                     # did the job finish today?
```
`-exec cmd {} \;` runs the command once per file; `-exec cmd {} +` runs it once with many files (faster). `xargs` is the other way to do this (file 05).

---

## 7. Disk usage: du and df

```bash
df -h                       # free space per mounted filesystem ("is the disk full?")
df -h /data                 # the filesystem that holds /data
du -sh practice-data        # the total size of a folder
du -sh * | sort -h          # the size of each item here, smallest → largest (GNU sort -h; macOS sort supports it too)
du -h --max-depth=1 /var/log | sort -h        # GNU (Linux)
du -h -d 1 /var/log | sort -h                 # BSD (macOS); newer GNU also accepts -d
```
```console
$ du -sk practice-data/landing | cut -f2
practice-data/landing
```
**"No space left on device"** is a classic production incident: Spark shuffle files, logs or temp files fill the disk. Check with `df -h`, find the culprit with `du`, and clean up old logs (file 14 covers the full troubleshooting steps).

---

## Clean up
```console
$ rm -r work
$ ls work
ls: work: No such file or directory
```
(On Linux, the message reads `ls: cannot access 'work': No such file or directory`.)

---

## Common mistakes
1. `rm -rf $VAR/` with an empty variable
2. `cp` overwriting a file silently
3. An unquoted `find -name *.csv` (the shell expands it before `find` runs)
4. `-delete` without testing the `find` command first
5. Copying when moving would do (slow, and doubles the storage)
6. Deleting processed files instead of archiving them (you lose the ability to reprocess)

## Interview questions
1. What does `mkdir -p` do, and why is it useful in scripts?
2. `cp` vs `mv` vs `rsync`?
3. Symbolic vs hard link?
4. How do you find files larger than 1 GB that were modified in the last 7 days?
5. How would you delete log files older than 30 days safely?
6. The disk is full. How do you find out what's using the space?
7. Why is `mv` atomic, and how is that useful?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#03-file-operations))
1. Create the folder structure `lake/bronze/orders/dt=2026-03-01` … `dt=2026-03-03` in one command.
2. Copy every landing CSV whose date is 03-03 or later into `work/process/`, then move them to `work/archive/2026-03/`.
3. Use `find` to list all files in `practice-data` smaller than 200 bytes.
4. Use `find` with `-exec` to show the first line (the header) of every landing CSV.
5. Write the command that deletes `.tmp` files older than 2 days under `/data/tmp`. What would you run first to check it?

**Next:** [04-viewing-files.md](04-viewing-files.md)
