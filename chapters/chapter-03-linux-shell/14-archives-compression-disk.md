# 14: Archives, Compression & Disk Management

## What you'll learn
- `tar`: create, list and extract archives
- `gzip`, `bzip2`, `xz`, `zstd`, `zip`: which to use when
- Splitting and joining big files: `split`, `cat`
- Checksums to verify transfers
- ⭐ Disk-full troubleshooting, step by step
- Log rotation with `logrotate`

---

## 1. tar: bundle files

`tar` packs many files into one archive (and usually compresses it at the same time).
```console
$ mkdir -p a_demo
$ tar -czf a_demo/landing.tar.gz -C practice-data landing
$ tar -tzf a_demo/landing.tar.gz | sort
landing/
landing/README.txt
landing/orders_2026-03-01.csv
landing/orders_2026-03-02.csv
landing/orders_2026-03-03.csv
landing/orders_2026-03-04.csv
$ mkdir -p a_demo/restore && tar -xzf a_demo/landing.tar.gz -C a_demo/restore
$ ls a_demo/restore/landing | wc -l
5
```
| Flag | Meaning |
|---|---|
| `-c` / `-x` / `-t` | **C**reate / e**x**tract / lis**t** |
| `-z` / `-j` / `-J` | gzip / bzip2 / xz compression |
| `-f file` | The archive file name (must be followed by the name) |
| `-v` | Verbose |
| `-C dir` | Change into `dir` first (control the paths inside the archive / where it extracts) |
| `--exclude='*.tmp'` | Skip files |

Memory aid: **c**reate **z**ipped **f**ile = `czf`; e**x**tract **z**ipped **f**ile = `xzf`; lis**t** = `tzf`.
⚠️ Check the contents with `-t` before extracting archives from elsewhere, so files don't spill all over the current directory (or overwrite existing files).

---

## 2. Compression formats

```console
$ cp practice-data/access.log a_demo/
$ gzip -k a_demo/access.log
$ ls a_demo/access.log*
a_demo/access.log
a_demo/access.log.gz
$ gzip -l a_demo/access.log.gz | awk 'NR == 2 {print ($1 < $2 ? "compressed is smaller" : "no gain")}'
compressed is smaller
$ gunzip -c a_demo/access.log.gz | wc -l
20
```
| Format | Speed | Ratio | Splittable in Spark/Hadoop | Typical use |
|---|---|---|---|---|
| **gzip** (`.gz`) | Fast | Good | ❌ | The default for CSV/JSON exports and logs |
| bzip2 (`.bz2`) | Slow | Better | ✅ | Older Hadoop data |
| xz (`.xz`) | Very slow | Best | ❌ | Long-term archives, software releases |
| **zstd** (`.zst`) | Very fast | Very good | ❌ (as a file) | Modern default: Kafka, Parquet, backups |
| **snappy** | Fastest | Lower | (inside Parquet/ORC) | The Parquet/ORC default codec in Spark |
| zip (`.zip`) | Fast | Good | ❌ | Windows users, multi-file bundles |

```bash
gzip file / gunzip file.gz        # replaces the original (use -k to keep it)
zstd file / unzstd file.zst
zip -r out.zip folder/ ; unzip out.zip -d dest/ ; unzip -l out.zip     # list without extracting
```
**Data engineering note:** a single big `.gz` file can't be split, so Spark reads it with **one task**: slow, and it can run out of memory. Prefer many medium-sized files, or columnar formats (Parquet) with internal compression.

---

## 3. Splitting big files

```console
$ tail -n +2 practice-data/access.log | split -l 8 - a_demo/part_
$ ls a_demo/part_*
a_demo/part_aa
a_demo/part_ab
a_demo/part_ac
$ wc -l a_demo/part_* | tail -1
19 total
$ cat a_demo/part_* | wc -l
19
```
(`split -l 8` = 8 lines per file. Here the 20-line log minus its first line (19 lines) becomes 8 + 8 + 3.)
```bash
split -b 100M huge.csv chunk_            # by size (careful: this can cut a line in half)
split -l 1000000 -d --additional-suffix=.csv data.csv part_   # GNU: numeric suffixes part_00.csv…
cat chunk_* > huge_restored.csv          # rejoin
```
To keep the CSV **header in every part**, loop with `head -1` plus each chunk, or use Python or Spark.

---

## 4. Checksums: did the file arrive intact?

```console
$ printf 'hello data\n' > a_demo/x.txt
$ openssl dgst -sha256 a_demo/x.txt | awk '{print $NF}'
eae6eb816cac79a54188ac1e70982d356acbed42370bfcd7a330a343bfe6d4bc
```
(The same content always gives the same hash. Change a single byte and the hash is completely different.)
```bash
sha256sum file > file.sha256          # Linux: create
sha256sum -c file.sha256              # Linux: verify ("file: OK")
shasum -a 256 file                    # macOS
md5sum file                           # older, but still common for "did it copy correctly"
```
Data vendors often deliver `data.csv.gz` together with `data.csv.gz.sha256`, so verify before loading. Cloud storage keeps checksums too (S3 ETags, `--checksum-algorithm`).

---

## 5. ⭐ "No space left on device": troubleshooting

This happens when logs, Spark shuffle/temp files, Docker images or forgotten exports fill a disk.
```bash
# 1. Which filesystem is full?
df -h                                   # look at Use% (100%) and the Mounted-on column
df -i                                   # also check INODES: millions of tiny files can exhaust them while space is still free

# 2. What's using it? Drill down from the full mount point.
sudo du -xh --max-depth=1 /var | sort -h | tail       # -x: stay on this filesystem (Linux)
sudo du -xh -d 1 /var | sort -h | tail                # BSD/macOS style
sudo find / -xdev -type f -size +1G -exec ls -lh {} \; 2>/dev/null   # the biggest files

# 3. Usual suspects
/var/log/…                 # unrotated logs        → logrotate, or delete/compress old ones
/tmp, /mnt/tmp, spark-local dirs   # shuffle/temp files from failed jobs
~/.cache, pip caches       # caches
/var/lib/docker            # images/containers     → docker system prune (careful)
core dumps, *.hprof        # Java heap dumps from OOM crashes

# 4. A deleted file that still uses space: a process holds it open
sudo lsof +L1              # open-but-deleted files → restart that process (or truncate it via /proc)
```
**Safe cleanup:** compress or move rather than delete when in doubt. Truncate a live log with `: > app.log` instead of `rm` (rm'ing a file a process has open doesn't free the space until the process closes it).

---

## 6. Log rotation: logrotate

```text
# /etc/logrotate.d/etl
/var/log/etl/*.log {
    daily
    rotate 14          # keep 14 old logs
    compress           # gzip the old ones
    delaycompress      # keep yesterday's uncompressed (easier to read)
    missingok
    notifempty
    copytruncate       # for apps that keep the file open (no restart needed)
}
```
Test it with `sudo logrotate -d /etc/logrotate.d/etl` (a debug dry run). Python's `RotatingFileHandler` (Chapter 2, file 08) is the in-application alternative.

---

## Clean up
```console
$ rm -r a_demo
```

---

## Common mistakes
1. `tar -xzf` from an untrusted source without listing it first
2. Huge single `.gz` files for Spark input (not splittable)
3. `gzip file` deleting the original when you needed it (use `-k`)
4. `rm` on a log that a process has open (the space isn't freed)
5. Forgetting inode exhaustion (`df -i`)
6. `split -b` cutting CSV rows in half

## Interview questions
1. How do you create and extract a `.tar.gz`?
2. gzip vs bzip2 vs snappy vs zstd: what are the trade-offs? Which are splittable?
3. The disk is full on a production server. Walk through your steps.
4. Why might deleting a big log file not free up any space?
5. How do you verify that a downloaded file isn't corrupted?
6. How would you split a 10 GB CSV into smaller files?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#14-archives-compression-disk))
1. Create `practice.tar.gz` from the whole `practice-data` folder, excluding `*.jsonl`, and list its contents.
2. Compress `access.log` with gzip (keeping the original) and compare the sizes with `ls -l`.
3. Split the data rows of `orders.csv` (without the header) into files of 5 lines, then add the header back to each part.
4. Write the commands you'd run, in order, when an alert says `/data` is 98% full.

**Next:** [15-cloud-and-data-cli.md](15-cloud-and-data-cli.md)
