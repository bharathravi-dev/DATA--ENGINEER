# 04: Viewing & Inspecting Files

## What you'll learn
- `cat`, `less`, `head`, `tail`, and `tail -f` for live logs
- Counting with `wc`
- Inspecting unknown files: `file`, `wc -c`, line endings, encodings
- Comparing files: `diff`, `cmp`, `comm`
- Viewing compressed files without extracting them: `zcat`, `zless`, `zgrep`
- A quick "profile this data file" checklist

---

## 1. cat, head, tail

```console
$ cat practice-data/products.csv
product_id,product_name,category,price
1,Laptop,Electronics,60000
2,Mouse,Electronics,800
3,Desk,Furniture,12000
4,Chair,Furniture,7000
$ head -n 3 practice-data/orders.csv
order_id,customer_id,order_date,amount,status
1,1,2026-01-05,60800,DELIVERED
2,2,2026-01-12,800,delivered
$ tail -n 2 practice-data/orders.csv
10,2,25/03/2026,1500,DELIVERED
11,9,2026-03-27,12a,DELIVERED
$ tail -n +2 practice-data/products.csv
1,Laptop,Electronics,60000
2,Mouse,Electronics,800
3,Desk,Furniture,12000
4,Chair,Furniture,7000
$ sed -n '5,6p' practice-data/orders.csv
4,3,2026-02-15,7000,CANCELLED
5,2,2026-02-20,19000,Delivered
```
| Command | Use |
|---|---|
| `cat f` | Print the whole file (small files only!) |
| `cat a b > c` | Concatenate files |
| `head -n 20 f` | The first 20 lines: **peek at the header and sample rows** |
| `tail -n 20 f` | The last 20 lines: the latest log entries |
| `tail -n +2 f` | Everything **from line 2**: skip the CSV header |
| `sed -n '100,110p' f` | Lines 100–110 |
| `cat -n f` | Show line numbers |

⚠️ **Never `cat` a huge file** (a 5 GB CSV floods the terminal). Use `head`, `tail` or `less`.

---

## 2. less: page through big files

```bash
less /var/log/syslog
less -S wide_file.csv     # -S: don't wrap long lines (scroll sideways with → ←)
less +F app.log           # follow mode, like tail -f (Ctrl+C to stop following, F to resume)
```
| Key in less | Does |
|---|---|
| `Space` / `b` | Page down / up |
| `g` / `G` | Go to the start / end |
| `/text` | Search forward (`n` = next, `N` = previous) |
| `?text` | Search backward |
| `-N` | Toggle line numbers |
| `q` | Quit |

`less` doesn't load the whole file into memory, so it opens multi-GB files instantly.

---

## 3. ⭐ tail -f: watch logs live

```bash
tail -f /var/log/airflow/scheduler.log          # print new lines as they're written (Ctrl+C to stop)
tail -F app.log                                  # -F: keeps following even if the log is rotated/recreated
tail -f app.log | grep --line-buffered ERROR     # only watch the errors
tail -n 100 -f spark-driver.log                  # the last 100 lines, then follow
```
This is your first move when a job is running and you want to see what it's doing.

---

## 4. Counting with wc

```console
$ wc -l practice-data/orders.csv
13 practice-data/orders.csv
$ wc -l < practice-data/orders.csv
13
$ echo $(( $(wc -l < practice-data/orders.csv) - 1 ))
12
$ wc -l practice-data/landing/*.csv
6 practice-data/landing/orders_2026-03-01.csv
1 practice-data/landing/orders_2026-03-02.csv
3 practice-data/landing/orders_2026-03-03.csv
4 practice-data/landing/orders_2026-03-04.csv
14 total
$ wc -c < practice-data/products.csv
136
```
`wc -l < file` prints just the number (no filename), which is handy in scripts. Subtract 1 for the header: 13 lines = 1 header + 12 data rows.

⚠️ **The missing-final-newline trap:** `wc -l` counts **newline characters**, not lines. If a file's last line has no trailing newline (common in some exports), `wc -l` undercounts by one. `awk 'END {print NR}'` counts the last line anyway:
```console
$ printf 'id\n1\n2' > no_final_newline.csv
$ wc -l < no_final_newline.csv
2
$ awk 'END {print NR}' no_final_newline.csv
3
$ tail -c 1 no_final_newline.csv | od -c | head -1
0000000 2
$ rm no_final_newline.csv
```
(The last byte is `2`, not `\n`. Keep this in mind when reconciling source and target row counts.)

| Option | Counts |
|---|---|
| `wc -l` | Lines (newlines) |
| `wc -w` | Words |
| `wc -c` | Bytes |
| `wc -m` | Characters (multi-byte aware) |

**Row-count checks** (source vs landed) are the simplest data-quality test there is: "the source said 1,000,000 rows; did 1,000,000 arrive?"

---

## 5. Inspecting unknown files

```bash
file practice-data/*            # guesses the type: "CSV text", "JSON data", "gzip compressed data", "ASCII text, with CRLF line terminators"
```
```console
$ file practice-data/customers.json
practice-data/customers.json: JSON...
$ head -c 60 practice-data/access.log
192.168.1.10 - - [01/Mar/2026:10:00:01 +0530] "GET /api/orde
```
### Line endings: CRLF vs LF
Windows files end lines with `\r\n` (CRLF); Linux uses `\n` (LF). A stray `\r` breaks comparisons (`"DELIVERED\r" != "DELIVERED"`) and shows up as `^M`.
```console
$ printf 'a,b\r\n1,2\r\n' > crlf.csv
$ cat -v crlf.csv
a,b^M
1,2^M
$ tr -d '\r' < crlf.csv | cat -v
a,b
1,2
$ rm crlf.csv
```
`cat -v` (or `cat -A` on Linux) makes invisible characters visible. `dos2unix file` also converts line endings.

### Encodings
```bash
file -i data.csv                # Linux: charset=utf-8 / iso-8859-1 (macOS: file -I)
iconv -f WINDOWS-1252 -t UTF-8 in.csv > out.csv     # convert an Excel export to UTF-8
```

---

## 6. Comparing files

```console
$ printf 'order_id,amount,status\n' > schema_v1.txt
$ printf 'order_id,amount,status,channel\n' > schema_v2.txt
$ diff schema_v1.txt schema_v2.txt
1c1
< order_id,amount,status
---
> order_id,amount,status,channel
$ diff -q practice-data/orders.csv practice-data/orders.csv && echo "identical"
identical
$ rm schema_v1.txt schema_v2.txt
```
| Command | Use |
|---|---|
| `diff a b` | Line-by-line differences (`<` = only in a, `>` = only in b) |
| `diff -u a b` | Unified format (what Git shows) |
| `diff -q a b` | Only say whether they differ |
| `cmp a b` | Byte comparison (binary files) |
| `comm -3 <(sort a) <(sort b)` | Lines unique to each **sorted** file: a quick "which ids are missing?" (file 06 explains `<( )`) |

```console
$ comm -23 <(printf '1\n2\n3\n4\n') <(printf '2\n4\n')
1
3
```
(`comm -23` shows the lines that are only in the first file: a set difference, like SQL `EXCEPT`.)

---

## 7. Compressed files: no extraction needed

```console
$ gzip -k practice-data/app.log -c > app.log.gz
$ zcat < app.log.gz | head -n 1
2026-03-01 09:00:01 INFO  [orders_etl] run started run_id=a1
$ zcat < app.log.gz | grep -c ERROR
3
$ rm app.log.gz
```
```bash
zcat big.csv.gz | head            # Linux; on macOS use `gzcat file.gz` or `zcat < file.gz`
zless big.csv.gz
zgrep "ERROR" app.log.*.gz        # grep inside rotated, compressed logs
```

---

## 8. "Profile this file" checklist
When a new data file arrives, before writing any code:
```bash
ls -lh file.csv                    # size (MB? GB?)
file file.csv                      # type, encoding, line endings
head -n 5 file.csv                 # header + sample rows: what's the delimiter? Is there a header?
wc -l file.csv                     # row count
tail -n 3 file.csv                 # truncated last line? a footer/trailer record?
cut -d, -f1 file.csv | sort | uniq -d | head    # duplicate keys? (file 05)
awk -F, '{print NF}' file.csv | sort | uniq -c  # do all rows have the same number of fields? (file 05)
```

---

## Common mistakes
1. `cat` on a huge file
2. Forgetting to subtract the header from `wc -l`, or trusting it when the last line has no trailing newline
3. Not noticing Windows CRLF line endings
4. Forgetting that `tail -f` stops following after log rotation (use `tail -F`)
5. Extracting huge archives just to peek inside (use `zcat | head`)

## Interview questions
1. How do you view the last 100 lines of a log and keep watching it?
2. How do you count the rows in a CSV, excluding the header?
3. How do you view a 10 GB file?
4. How would you compare two files? Two sorted lists of ids?
5. What are CRLF line endings, and why do they cause problems?
6. How do you search inside a `.gz` file without extracting it?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#04-viewing-files))
1. Print only the header line of every landing CSV, with each file's name.
2. Print lines 3–5 of `practice-data/app.log`.
3. Count the data rows (excluding the header) in `orders_2026-03-04.csv`.
4. Create a CRLF file with `printf`, detect it with `cat -v`, and fix it with `tr`.
5. Using `comm`, find the order ids that are in `orders_2026-03-01.csv` but not in `orders_2026-03-04.csv`.

**Next:** [05-text-processing.md](05-text-processing.md)
