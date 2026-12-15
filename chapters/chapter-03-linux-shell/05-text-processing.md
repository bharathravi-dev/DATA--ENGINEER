# 05: Text Processing ⭐

> **The most valuable file in this chapter.** With `grep`, `cut`, `sort`, `uniq`, `sed` and `awk`, you can answer questions about logs and CSV files in seconds, without writing a program. Interviewers love "find the top 10 IPs in this log" questions.
> Run from the chapter folder.

## What you'll learn
- `grep`: search lines (regex, counts, context, recursive)
- `cut`: extract columns
- `sort` and `uniq`: sort, dedupe, count, and the famous **top-N pipeline**
- `tr`: translate or delete characters
- `sed`: find-and-replace, print or delete lines
- ⭐ `awk`: a mini language for columns, filters, sums and group-bys
- `xargs`: turn lines into arguments
- `jq`: query JSON and JSON Lines
- How each one maps to SQL and Spark

---

## 1. grep: find lines

```console
$ grep ERROR practice-data/app.log
2026-03-01 09:00:03 ERROR [orders_etl] db connection failed attempt=1
2026-03-02 09:00:02 ERROR [orders_etl] empty input file=orders_2026-03-02.csv
2026-03-02 09:00:02 ERROR [orders_etl] run failed run_id=a2 seconds=1.1
$ grep -c WARNING practice-data/app.log
2
$ grep -i "delivered" practice-data/orders.csv | wc -l
9
$ grep -vc "^order_id" practice-data/orders.csv
12
$ grep -n "12a" practice-data/orders.csv
13:11,9,2026-03-27,12a,DELIVERED
$ grep -o "rows=[0-9]*" practice-data/app.log
rows=12
rows=8
rows=5
rows=0
$ grep -E " (ERROR|WARNING) " practice-data/app.log | wc -l
5
$ grep -wc "run" practice-data/app.log
8
$ grep -A1 "bad date" practice-data/app.log
2026-03-01 09:00:02 WARNING [orders_etl] bad date order_id=10 value=25/03/2026
2026-03-01 09:00:03 ERROR [orders_etl] db connection failed attempt=1
$ grep -l "DELIVERED" practice-data/landing/*.csv
practice-data/landing/orders_2026-03-01.csv
practice-data/landing/orders_2026-03-03.csv
practice-data/landing/orders_2026-03-04.csv
$ grep -rl "orders_etl" practice-data
practice-data/app.log
$ grep -Fc "[orders_etl]" practice-data/app.log
11
$ grep -Ec '" 5[0-9]{2} ' practice-data/access.log
3
```
| Option | Meaning |
|---|---|
| `-i` | Ignore case |
| `-v` | Invert: lines that **don't** match |
| `-c` | Count the matching lines |
| `-n` | Show line numbers |
| `-o` | Print only the matched part |
| `-E` | Extended regex (`\|`, `+`, `?`, `{n}`, `()` without backslashes) |
| `-F` | Fixed string (no regex), so `[`, `.` and `*` are literal. Also faster |
| `-w` | Whole word only (`run` doesn't match `run_id`) |
| `-x` | The whole line must match |
| `-A n` / `-B n` / `-C n` | n lines **after** / **before** / around each match (context) |
| `-r` / `-R` | Recursive through folders |
| `-l` / `-L` | Only the names of files that match / don't match |
| `-h` / `-H` | Hide / show filenames |
| `-m n` | Stop after n matches |
| `--include="*.py"` | Limit recursive search to some files |
| `-e p1 -e p2` | Several patterns |

**Regex reminders** (more in [Chapter 2, file 06](../chapter-02-python/06-strings-and-regex.md#4-regular-expressions-re)): `^` start, `$` end, `.` any character, `[0-9]` a digit, `*` 0+, `+` 1+ (with `-E`). Use `[0-9]` rather than `\d`, which only works in GNU `grep -P`.

---

## 2. cut: extract columns

```console
$ cut -d, -f1,5 practice-data/orders.csv | head -4
order_id,status
1,DELIVERED
2,delivered
3,DELIVERED 
$ cut -d' ' -f1 practice-data/access.log | head -2
192.168.1.10
192.168.1.11
$ cut -c1-10 practice-data/app.log | sort -u
2026-03-01
2026-03-02
```
| Option | Meaning |
|---|---|
| `-d,` | The delimiter (one character: `,`, `' '`, `$'\t'`) |
| `-f1,3` / `-f2-4` / `-f3-` | Fields 1 and 3 / 2 to 4 / 3 to the end |
| `-c1-10` | Characters 1–10 (fixed-width files) |

⚠️ `cut` doesn't understand **quoted CSV** (`"Kumar, Asha",42` splits inside the quotes). For real CSVs with quoted fields, use `csvkit` (`csvcut`), `awk` with care, Python, DuckDB or Spark.
⚠️ `cut -d' '` treats **every** space as a separator, so it breaks on double spaces (like `INFO  [`). `awk` handles runs of whitespace.

---

## 3. ⭐ sort & uniq: the top-N pipeline

```console
$ cut -d' ' -f1 practice-data/access.log | sort | uniq -c | sort -rn | head -3
6 192.168.1.10
5 10.0.0.5
3 192.168.1.11
```
**Read it left to right:** take the IPs → sort them (so identical values are adjacent) → `uniq -c` counts each group → sort by count, numerically, descending → keep the top 3.
That's `SELECT ip, COUNT(*) FROM access GROUP BY ip ORDER BY 2 DESC LIMIT 3` in one line.

```console
$ tail -n +2 practice-data/orders.csv | cut -d, -f5 | tr -d ' ' | tr '[:lower:]' '[:upper:]' | sort | uniq -c | sort -rn
9 DELIVERED
1 SHIPPED
1 PENDING
1 CANCELLED
$ cut -d, -f1 practice-data/orders.csv | sort | uniq -d
8
$ tail -n +2 practice-data/products.csv | sort -t, -k4,4nr | head -2
1,Laptop,Electronics,60000
3,Desk,Furniture,12000
$ printf '10\n9\n100\n' | sort
10
100
9
$ printf '10\n9\n100\n' | sort -n
9
10
100
```
| Command | Meaning |
|---|---|
| `sort` | Text sort (as the last example shows, `"100"` sorts before `"9"` as text!) |
| `sort -n` / `-r` / `-u` | Numeric / reverse / unique |
| `sort -t, -k4,4n` | Split on `,` and sort by field 4 **only**, numerically (`-k4` alone means "from field 4 to the end of the line") |
| `sort -k2,2 -k4,4nr` | Several keys: field 2 ascending, then field 4 numeric descending |
| `sort -h` | Human sizes (`2K < 1M < 3G`), used with `du -h` |
| `sort -S 2G --parallel=4` | (GNU) Use more memory or threads for huge files. `sort` handles files bigger than RAM by spilling to disk |
| `uniq` | Remove **adjacent** duplicates (so **sort first!**) |
| `uniq -c` / `-d` / `-u` | Count / only the duplicated lines / only the unique lines |

> ⚠️ **`uniq` only collapses neighbouring identical lines.** Without `sort`, `A B A` stays `A B A`.
> Locale can change sort order (case, accents). For byte-order sorting that's identical on every machine, use `LC_ALL=C sort` (also much faster).

---

## 4. tr: translate characters

```console
$ echo "Delivered,SHIPPED" | tr '[:upper:]' '[:lower:]'
delivered,shipped
$ echo "a,,b,,,c" | tr -s ','
a,b,c
$ echo "order 7: 7,000" | tr -d ','
order 7: 7000
$ head -2 practice-data/products.csv | tr ',' '\t'
product_id	product_name	category	price
1	Laptop	Electronics	60000
```
`tr` works on **characters**, not words: `tr 'abc' 'xyz'` maps a→x, b→y, c→z. It reads only from stdin (`tr … < file`). Common uses: change case, convert delimiters, delete `\r` (`tr -d '\r'`), squeeze repeated spaces (`tr -s ' '`).

---

## 5. sed: stream editor

```console
$ sed 's/Electronics/ELEC/' practice-data/products.csv | head -3
product_id,product_name,category,price
1,Laptop,ELEC,60000
2,Mouse,ELEC,800
$ sed '1d' practice-data/products.csv | head -1
1,Laptop,Electronics,60000
$ sed -n '/ERROR/p' practice-data/app.log | wc -l
3
$ echo "2026-03-01" | sed -E 's/([0-9]{4})-([0-9]{2})-([0-9]{2})/\3\/\2\/\1/'
01/03/2026
$ sed -n '4p' practice-data/orders.csv | sed 's/$/|/'
3,1,2026-02-03,12000,DELIVERED |
$ sed -n '4p' practice-data/orders.csv | sed -e 's/ *$//' -e 's/$/|/'
3,1,2026-02-03,12000,DELIVERED|
$ echo "a-b-c" | sed 's/-/_/g'
a_b_c
```
| Command | Meaning |
|---|---|
| `s/old/new/` | Replace the first match on each line |
| `s/old/new/g` | Replace **all** matches on the line |
| `s/old/new/I` | Case-insensitive (GNU) |
| `s#/path/a#/path/b#` | Any delimiter works, which helps with paths |
| `-E` | Extended regex; `\1`, `\2` = captured groups |
| `-n '5p'` / `-n '5,10p'` / `-n '/re/p'` | Print only line 5 / lines 5–10 / matching lines |
| `'1d'` / `'/^$/d'` / `'/^#/d'` | Delete line 1 / empty lines / comment lines |
| `-e cmd1 -e cmd2` | Several commands |
| `'s/ *$//'` | Trim trailing spaces |

### ⚠️ Editing in place
```bash
sed -i 's/old/new/g' file            # GNU/Linux
sed -i '' 's/old/new/g' file         # macOS/BSD (an empty backup suffix is required)
sed -i.bak 's/old/new/g' file        # works on both: keeps file.bak as a backup
```
In pipelines, prefer writing a **new** file (`sed … in.csv > out.csv`) over editing the source in place. Raw files should stay untouched.

---

## 6. ⭐ awk: columns, filters and aggregations

`awk` processes input **line by line**, splits each line into **fields** `$1, $2, …` (`$0` = the whole line), and runs `pattern { action }` rules.
```
awk -F',' 'NR > 1 && $4 > 10000 { print $2 }' file
     │      └── pattern ──┘   └─ action ─┘
     └ field separator (default: runs of spaces/tabs)
```
| Built-in | Meaning |
|---|---|
| `$1…$NF` | The fields; `$NF` = the last field |
| `NF` | The number of fields on this line |
| `NR` | The line (record) number across all input |
| `FNR` | The line number within the current file |
| `FS` / `OFS` | Input / output field separators |
| `BEGIN {…}` / `END {…}` | Run before the first line / after the last line |

### Select, filter, compute
```console
$ awk -F, 'NR > 1 {print $1, $4}' practice-data/products.csv
1 60000
2 800
3 12000
4 7000
$ awk -F, 'NR > 1 && $4 > 10000 {print $2}' practice-data/products.csv
Laptop
Desk
$ awk -F, 'NR > 1 {sum += $4} END {print sum}' practice-data/products.csv
79800
$ awk 'BEGIN {FS=","; OFS="|"} NR > 1 {print $2, $3}' practice-data/products.csv | head -2
Laptop|Electronics
Mouse|Electronics
```

### GROUP BY with associative arrays
```console
$ awk -F, 'NR > 1 {total[$3] += $4} END {for (c in total) print c, total[c]}' practice-data/products.csv | sort
Electronics 60800
Furniture 19000
$ awk '{print $9}' practice-data/access.log | sort | uniq -c | sort -rn
12 200
2 500
2 429
1 503
1 404
1 403
1 201
$ awk '{sum[$7] += $11; n[$7]++} END {for (p in sum) printf "%s %.3f %d\n", p, sum[p]/n[p], n[p]}' practice-data/access.log | sort -k2,2nr | head -3
/api/orders 0.646 10
/api/orders/7 0.165 2
/api/customers 0.155 2
$ awk '$9 >= 500 {e++} END {printf "%.1f%%\n", 100 * e / NR}' practice-data/access.log
15.0%
```
`for (k in arr)` visits keys in **no guaranteed order**, so pipe the result into `sort`.

### Data-quality checks with awk
```console
$ awk -F, '{print NF}' practice-data/orders.csv | sort | uniq -c
13 5
$ awk -F, '{print NF}' practice-data/landing/orders_2026-03-03.csv | uniq -c
3 6
$ awk -F, 'NR > 1 && $4 !~ /^[0-9]+$/ {print "line " NR ": bad amount [" $4 "]"}' practice-data/orders.csv
line 11: bad amount []
line 13: bad amount [12a]
$ awk '!seen[$0]++' practice-data/orders.csv | wc -l
12
```
- The first two check that **every row has the same number of fields** (5 expected; the 03-03 file has 6, so its schema drifted).
- `$4 !~ /^[0-9]+$/` finds non-numeric amounts.
- `!seen[$0]++` is the classic **dedupe-while-keeping-order** idiom: print a line only the first time it's seen. (13 lines → 12: the duplicate order 8 is removed.)

### Parsing log lines
```console
$ awk '/run (finished|failed)/ {split($NF, kv, "="); print $4, kv[2]}' practice-data/app.log
[orders_etl] 4.2
[customers_etl] 4.0
[orders_etl] 1.1
[customers_etl] 3.0
$ awk '{print substr($4, 14, 5)}' practice-data/access.log | uniq -c | head -3
4 10:00
2 10:01
3 10:02
```
(The second one counts requests per minute: `$4` is `[01/Mar/2026:10:00:01`, and characters 14–18 are `HH:MM`.)

### JOIN two files (NR == FNR idiom)
```console
$ awk -F, 'NR == FNR {name[$1] = $2; next} FNR > 1 {print $1, $2, ($2 in name ? name[$2] : "UNKNOWN")}' practice-data/customers.csv practice-data/orders.csv | tail -3
9 5 Farhan
10 2 Bhavna
11 9 UNKNOWN
```
While reading the first file (`NR == FNR`), build a lookup table; for the second file, look each row up. It's a hash join (like a Spark broadcast join) in one line.

**When to stop using awk:** once the logic needs more than ~3 lines, quoted CSVs, dates or tests, switch to Python (Chapter 2).

---

## 7. xargs: lines → arguments

Some commands take **arguments**, not stdin (`rm`, `wc file`, `mv`). `xargs` bridges the gap:
```console
$ ls practice-data/landing/*.csv | xargs wc -l | tail -1
14 total
$ printf '%s\n' a b c | xargs -I{} echo "processing {}"
processing a
processing b
processing c
$ printf '%s\n' 1 2 3 4 | xargs -n 2 echo
1 2
3 4
```
```bash
find /data/in -name "*.csv" -print0 | xargs -0 gzip            # -print0/-0: safe with spaces in names
cat tables.txt | xargs -P 4 -I{} ./ingest_table.sh {}          # run 4 ingestions in PARALLEL
find . -name "*.tmp" -mtime +2 | xargs rm -f                    # (prefer find -delete)
```

---

## 8. jq: the grep / awk of JSON

`jq` queries JSON from the command line. It's essential for API responses, cloud CLI output (`aws … --output json`) and JSON Lines.
```console
$ jq length practice-data/customers.json
5
$ jq -r '.[].name' practice-data/customers.json
Anil
Bhavna
Chetan
Deepa
Farhan
$ jq -r '.[] | select(.address.city == "Mumbai") | .name' practice-data/customers.json
Bhavna
$ jq -c '.[] | {id: .customer_id, city: .address.city, pincode: (.address.pincode // "n/a")}' practice-data/customers.json | head -3
{"id":1,"city":"Bangalore","pincode":"560001"}
{"id":2,"city":"Mumbai","pincode":"400001"}
{"id":3,"city":"Chennai","pincode":"n/a"}
$ jq -r '.[] | [.customer_id, .name, .address.city] | @csv' practice-data/customers.json | head -2
1,"Anil","Bangalore"
2,"Bhavna","Mumbai"
$ jq -R -c 'fromjson? | select(.event == "purchase") | {user_id, amount}' practice-data/events.jsonl
{"user_id":1,"amount":60800}
$ jq -R -r 'fromjson? | .user_id' practice-data/events.jsonl | sort | uniq -c
5 1
4 2
```
| jq | Meaning |
|---|---|
| `.` | The whole input |
| `.field`, `.a.b` | A field / a nested field |
| `.[]` | Iterate over an array |
| `select(cond)` | Filter |
| `{a: .x}` / `[.x, .y]` | Build an object / an array |
| `//` | Default for null/missing (`.pincode // "n/a"`) |
| `-r` | Raw strings (no quotes) |
| `-c` | Compact, one JSON per line (JSONL output) |
| `@csv`, `@tsv` | Format arrays as CSV/TSV |
| `length`, `keys`, `map(f)`, `group_by(.k)`, `sort_by(.k)` | Functions |
| `-R 'fromjson?'` | Read raw lines and parse each one, **skipping bad lines** (the `?` suppresses errors) |

Without `-R 'fromjson?'`, plain `jq` stops at the first broken line of a JSONL file (`events.jsonl` line 8).

---

## 9. Mapping to SQL and Spark

| Question | Shell | SQL | PySpark |
|---|---|---|---|
| Filter rows | `grep`, `awk '$9==500'` | `WHERE` | `filter()` |
| Select columns | `cut -d, -f1,3`, `awk '{print $1}'` | `SELECT a, c` | `select()` |
| Count rows | `wc -l` | `COUNT(*)` | `count()` |
| Distinct | `sort -u` | `DISTINCT` | `distinct()` |
| Group + count | `sort \| uniq -c` | `GROUP BY … COUNT(*)` | `groupBy().count()` |
| Group + sum | `awk '{s[$1]+=$2}'` | `GROUP BY … SUM()` | `groupBy().agg(sum)` |
| Top N | `sort -rn \| head` | `ORDER BY … LIMIT` | `orderBy().limit()` |
| Find duplicates | `sort \| uniq -d` | `HAVING COUNT(*) > 1` | `groupBy().count().filter("count > 1")` |
| Dedupe | `awk '!seen[$0]++'` | `ROW_NUMBER()` | `dropDuplicates()` |
| Join | `awk 'NR==FNR…'`, `join` | `JOIN` | `join()` |
| Replace | `sed 's/a/b/g'` | `REPLACE()` | `regexp_replace()` |

Shell tools are perfect for quick investigation of files up to a few GB on one machine. For repeatable pipelines on big data, use Spark or SQL.

---

## Common mistakes
1. `uniq` without `sort` first
2. `sort` without `-n` on numbers
3. `sort -k4` instead of `-k4,4` (the key runs to the end of the line)
4. `cut` on quoted CSVs, or on text with repeated spaces
5. Forgetting to skip the header (`tail -n +2` or `NR > 1`)
6. `grep "1.0"` (the `.` matches any character; use `grep -F`)
7. `sed -i` portability between Linux and macOS
8. Relying on the order of `awk`'s `for (k in arr)`

## Interview questions
1. Find the top 10 most frequent IP addresses in an access log.
2. Count the HTTP 5xx errors in a log.
3. How do you remove duplicate lines while keeping their order?
4. What's the difference between `sort | uniq` and `sort -u`? *(Same output; `uniq -c` adds counts.)*
5. Replace every "foo" with "bar" in a file. How does this differ on macOS?
6. Print the 3rd column of a CSV, skipping the header.
7. Sum a column with awk.
8. Find the lines in file A that aren't in file B.
9. Extract a field from JSON in the shell.
10. Why does `uniq` need sorted input?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#05-text-processing))
1. List the distinct HTTP methods (GET, POST…) in `access.log` with their counts.
2. Find the IPs that received at least one 4xx response.
3. Show the total bytes served (field 10) per IP, largest first.
4. From `app.log`, count the log lines per job (`[orders_etl]`, `[customers_etl]`).
5. Convert `products.csv` to pipe-delimited, without the header, with the category in uppercase.
6. Using `jq`, output `name,city` CSV lines for the customers who have a `premium` tag.
7. Find the slowest request (field 11) in `access.log` and print its time and path.

**Next:** [06-pipes-and-redirection.md](06-pipes-and-redirection.md)
