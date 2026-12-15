# 10: Bash Scripting Basics ⭐

## What you'll learn
- Script anatomy: shebang, comments, running scripts
- Variables, **quoting rules** (the #1 source of bash bugs), parameter expansion
- Script arguments: `$1`, `$@`, `$#`, `shift`
- Conditions: `if`, `[[ ]]`, file/string/number tests, `case`
- Loops: `for`, `while`, reading files line by line
- Functions, `local`, return values
- Arithmetic and arrays
- When bash is the right tool, and when to switch to Python

---

## 1. Your first script

```console
$ mkdir -p scripts && cat > scripts/hello.sh <<'EOF'
> #!/usr/bin/env bash
> # hello.sh: greet the user and show a count
> name="${1:-data engineer}"          # first argument, or a default
> echo "Hello, ${name}!"
> echo "orders file has $(tail -n +2 practice-data/orders.csv | wc -l | tr -d ' ') rows"
> EOF
$ chmod +x scripts/hello.sh
$ ./scripts/hello.sh
Hello, data engineer!
orders file has 12 rows
$ ./scripts/hello.sh Asha
Hello, Asha!
orders file has 12 rows
$ bash scripts/hello.sh Ravi
Hello, Ravi!
orders file has 12 rows
```
- **Shebang** `#!/usr/bin/env bash` on the first line: "run this file with bash" (`env` finds bash on the PATH). Always use bash for scripts.
- Run it with `./script.sh` (it needs `chmod +x`) or `bash script.sh`.
- `#` starts a comment.
- **Use the `.sh` extension, lowercase names and underscores**: `ingest_orders.sh`.

---

## 2. Variables & ⭐ quoting

```console
$ file="practice-data/orders.csv"
$ echo "$file"
practice-data/orders.csv
$ echo "rows in ${file}: $(wc -l < "$file" | tr -d ' ')"
rows in practice-data/orders.csv: 13
$ greeting='single quotes: $file is not expanded'
$ echo "$greeting"
single quotes: $file is not expanded
```
| Quote | Behaviour |
|---|---|
| `"double"` | Expands `$var`, `$(cmd)`, `\`; keeps spaces. **Use these by default** |
| `'single'` | Completely literal: nothing is expanded |
| no quotes | Splits on spaces **and** expands globs: dangerous |

### ⭐ Why you must quote variables
```console
$ name="my report.csv"
$ printf '[%s]\n' $name
[my]
[report.csv]
$ printf '[%s]\n' "$name"
[my report.csv]
$ pattern="*.log"
$ cd practice-data && echo $pattern && echo "$pattern" && cd ..
access.log app.log
*.log
```
Unquoted, `$name` became **two arguments**, and `$pattern` was **expanded as a glob**. With `rm $name`, that deletes the wrong files. **Rule: always write `"$var"` unless you specifically want splitting.**

`${var}` braces separate a variable from the text around it: `"${table}_backup"` (without the braces, bash looks for a variable named `table_backup`).

### Parameter expansion (built-in string tools)
```console
$ f="landing/orders_2026-03-01.csv"
$ echo "${f##*/}"
orders_2026-03-01.csv
$ echo "${f%/*}"
landing
$ echo "${f%.csv}"
landing/orders_2026-03-01
$ base="${f##*/}"; d="${base#orders_}"; echo "${d%.csv}"
2026-03-01
$ echo "${#base}"
21
$ echo "${f/orders/customers}"
landing/customers_2026-03-01.csv
$ unset maybe; echo "${maybe:-default-value}"
default-value
```
| Syntax | Meaning | Mnemonic |
|---|---|---|
| `${var:-default}` | The default if var is unset or empty | |
| `${var:=default}` | Same, and also assigns it | |
| `${var:?message}` | **Exit with an error** if unset or empty (safety!) | |
| `${var#pattern}` / `${var##pattern}` | Remove the shortest / longest match from the **start** | `#` is on the left of `$` on the keyboard |
| `${var%pattern}` / `${var%%pattern}` | Remove the shortest / longest match from the **end** | `%` is on the right |
| `${var/old/new}` / `${var//old/new}` | Replace the first / all occurrences | |
| `${#var}` | Length | |
| `${var,,}` / `${var^^}` | Lowercase / uppercase (**bash 4+**; not in macOS bash 3.2) | |

These are faster than calling `basename`, `dirname`, `sed` or `cut` in loops.

---

## 3. Script arguments

```console
$ cat > scripts/args.sh <<'EOF'
> #!/usr/bin/env bash
> echo "script: $0"
> echo "count:  $#"
> echo "first:  ${1:-<none>}"
> echo "all:    $*"
> for arg in "$@"; do echo "  - $arg"; done
> EOF
$ bash scripts/args.sh orders "2026-03-01" "my file.csv"
script: scripts/args.sh
count:  3
first:  orders
all:    orders 2026-03-01 my file.csv
  - orders
  - 2026-03-01
  - my file.csv
```
| Variable | Meaning |
|---|---|
| `$0` | The script name |
| `$1 … $9`, `${10}` | Positional arguments |
| `$#` | The number of arguments |
| `"$@"` | **All the arguments, each kept separate**: use this to pass them on |
| `"$*"` | All the arguments joined into one string |
| `shift` | Drop `$1` and move the rest down (used in argument-parsing loops) |
| `$?` / `$$` / `$!` | The last exit code / this PID / the last background PID |

**Validate the arguments early:**
```bash
if [[ $# -lt 1 ]]; then
  echo "usage: $0 <run_date YYYY-MM-DD> [table]" >&2      # errors go to stderr
  exit 2                                                 # by convention, 2 = usage error
fi
run_date="$1"
table="${2:-orders}"
```
Proper option parsing (`--dry-run`, `-d 2026-03-01`) is covered in file 11.

---

## 4. Conditions

```console
$ f="practice-data/orders.csv"
$ if [[ -f "$f" ]]; then echo "exists"; else echo "missing"; fi
exists
$ rows=$(tail -n +2 "$f" | wc -l | tr -d ' ')
$ if (( rows > 10 )); then echo "big file: $rows rows"; fi
big file: 12 rows
$ status="DELIVERED"
$ if [[ "$status" == "DELIVERED" || "$status" == "SHIPPED" ]]; then echo "fulfilled"; fi
fulfilled
$ d="2026-03-01"
$ [[ "$d" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] && echo "valid date format"
valid date format
$ [[ -s practice-data/landing/orders_2026-03-02.csv ]] && echo "not empty (has a header)"
not empty (has a header)
```
### Test operators (inside `[[ ]]`)
| File tests | | String tests | | Numbers (or use `(( ))`) | |
|---|---|---|---|---|---|
| `-f path` | A regular file exists | `-z "$s"` | Empty | `-eq` `-ne` | = ≠ |
| `-d path` | A directory exists | `-n "$s"` | Not empty | `-lt` `-le` | < ≤ |
| `-e path` | Anything exists | `"$a" == "$b"` | Equal | `-gt` `-ge` | > ≥ |
| `-s path` | Exists and size > 0 | `"$a" != "$b"` | Not equal | `(( a > b ))` | Arithmetic comparison |
| `-r` `-w` `-x` | Readable / writable / executable | `"$s" == *.csv` | Glob match | | |
| `a -nt b` | a is newer than b | `"$s" =~ regex` | Regex match | | |

- Prefer **`[[ ]]`** (bash) over `[ ]` (old POSIX `test`). It's safer with empty variables and supports `&&`, `||`, `==` globs and `=~`.
- Use **`(( ))`** for numbers: `(( count > 0 ))`. `[[ 10 > 9 ]]` compares **as strings** (and returns false!).
- In `[ ]` you must quote: `[ -z $x ]` breaks when x is empty; `[[ -z $x ]]` doesn't.

### case: matching patterns
```console
$ f="orders_2026-03-01.csv.gz"
$ case "$f" in
>   *.csv)      echo "plain csv" ;;
>   *.csv.gz)   echo "gzipped csv" ;;
>   *.json|*.jsonl) echo "json" ;;
>   *)          echo "unknown type" ;;
> esac
gzipped csv
```

---

## 5. Loops

```console
$ for f in practice-data/landing/orders_*.csv; do
>   echo "$(basename "$f"): $(( $(wc -l < "$f") - 1 )) rows"
> done
orders_2026-03-01.csv: 5 rows
orders_2026-03-02.csv: 0 rows
orders_2026-03-03.csv: 2 rows
orders_2026-03-04.csv: 3 rows
$ for i in 1 2 3; do echo "attempt $i"; done
attempt 1
attempt 2
attempt 3
$ for (( i = 0; i < 3; i++ )); do printf '%s ' "$i"; done; echo
0 1 2
$ n=0; while (( n < 3 )); do n=$(( n + 1 )); done; echo "n=$n"
n=3
```
### ⭐ Reading a file line by line (the right way)
```console
$ while IFS=, read -r id name category price; do
>   [[ "$id" == "product_id" ]] && continue
>   (( price > 10000 )) && echo "$name costs $price"
> done < practice-data/products.csv
Laptop costs 60000
Desk costs 12000
```
- `IFS=,` splits each line on commas into the named variables; `-r` keeps backslashes literal. **Always use `read -r`.**
- `done < file` feeds the file into the loop. **Don't use `for line in $(cat file)`**: it splits on spaces, not lines, and loads everything into memory.
- ⚠️ A loop at the end of a pipe (`cat f | while read …`) runs in a **subshell**, so variables set inside are lost afterwards. Use `done < file` or `done < <(cmd)`.
- ⚠️ `read` skips a last line that has no trailing newline. Handle it with `while IFS= read -r line || [[ -n "$line" ]]`.
- Bash loops are slow on big files (thousands of lines a second). For processing data rows, use `awk` or Python; use bash to orchestrate.

### Loops over dates (backfills)
Date arithmetic differs between GNU and BSD `date` (file 01), so here's a portable way that uses Python for the dates:
```console
$ for d in $(python3 -c "import datetime as t; s=t.date(2026,3,1); print(*[s+t.timedelta(n) for n in range(3)])"); do
>   echo "processing $d"
> done
processing 2026-03-01
processing 2026-03-02
processing 2026-03-03
```
```bash
# Linux (GNU date) only:
d=2026-03-01; while [[ "$d" < 2026-03-04 ]]; do echo "$d"; d=$(date -I -d "$d + 1 day"); done
```

---

## 6. Functions

```console
$ count_rows() {
>   local file="$1"                       # local: doesn't leak into the rest of the script
>   echo $(( $(wc -l < "$file") - 1 ))    # "return" data by printing it
> }
$ is_csv() { [[ "$1" == *.csv ]]; }       # the exit status of the last command = the function's result
$ rows=$(count_rows practice-data/products.csv); echo "products: $rows"
products: 4
$ is_csv data.csv && echo "yes, csv"
yes, csv
$ is_csv data.json || echo "not csv"
not csv
```
- Functions take arguments as `$1 … $@`, just like scripts.
- Return **data** by printing it (and capture it with `$( )`); return **success or failure** with `return 0` / `return 1`.
- Always declare internal variables with `local`. Without it, every variable in a function is global.
- Define functions **before** you call them.

---

## 7. Arithmetic & arrays

```console
$ a=7; b=3
$ echo $(( a + b )) $(( a * b )) $(( a / b )) $(( a % b )) $(( a ** 2 ))
10 21 2 1 49
$ (( a++ )); echo "$a"
8
$ echo "scale=2; 7 / 3" | bc
2.33
$ awk 'BEGIN {printf "%.2f\n", 7/3}'
2.33
```
Bash arithmetic is **integer only** (`7 / 3 = 2`). For decimals, use `bc`, `awk` or Python.

```console
$ tables=(orders customers "order items")
$ echo "count: ${#tables[@]}"
count: 3
$ echo "first: ${tables[0]}"
first: orders
$ for t in "${tables[@]}"; do echo "- $t"; done
- orders
- customers
- order items
$ tables+=(products); echo "${tables[@]}"
orders customers order items products
```
**Bash 4+ only** (not in macOS's default bash 3.2):
```bash
declare -A row_counts=([orders]=12 [customers]=5)    # associative array (a dict)
echo "${row_counts[orders]}"
for k in "${!row_counts[@]}"; do echo "$k=${row_counts[$k]}"; done
mapfile -t files < <(ls landing/*.csv)               # read lines into an array
```

---

## 8. Bash or Python?

| Use bash for | Use Python for |
|---|---|
| Gluing commands together (copy, move, call CLIs, run jobs) | Parsing and transforming data |
| Simple checks: file exists? row count? exit code? | Complex logic, dates, JSON, APIs |
| Container entrypoints, CI steps, cluster init scripts | Anything over ~100 lines, or that needs tests |
| Quick one-off automation | Error handling with retries and structured logging |

A good rule: **if a bash script needs arrays of records, nested ifs, or arithmetic on decimals, rewrite it in Python.**

---

## Clean up
```console
$ rm -r scripts
```

---

## Common mistakes
1. Unquoted variables (`rm $file`)
2. Spaces around `=` in assignments (`x = 1`)
3. `[ $x == y ]` with an empty `$x` (use `[[ ]]` and quotes)
4. `[[ 10 > 9 ]]` for numbers (string comparison; use `(( ))`)
5. `for line in $(cat file)`
6. Variables lost in a `| while read` subshell
7. Forgetting `local` in functions
8. Expecting decimals from `$(( ))`
9. Using bash 4 features on macOS bash 3.2 (or in `sh`)

## Interview questions
1. What does the shebang line do?
2. Single vs double quotes?
3. Why should you quote variables? Give a failure example.
4. What's the difference between `$@` and `$*`?
5. `[ ]` vs `[[ ]]` vs `(( ))`?
6. How do you read a file line by line in bash?
7. How do you return a value from a bash function?
8. How do you check whether a file exists and isn't empty?
9. How do you get a filename without its extension in pure bash?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#10-bash-scripting-basics))
1. Write `rowcount.sh` that takes one or more CSV paths and prints `name: N rows` (excluding the header) for each, printing an error to stderr (and continuing) for missing files.
2. Using parameter expansion only, extract `2026-03-04` from `practice-data/landing/orders_2026-03-04.csv`.
3. Write a function `require_file` that exits with code 3 and a message if its argument isn't a non-empty file.
4. Loop over `customers.csv` with `while IFS=, read -r` and print `Name (City)` for every customer.
5. Write a `case` statement that maps `dev|test|prod` to a bucket name, and exits with an error for anything else.

**Next:** [11-bash-scripting-production.md](11-bash-scripting-production.md)
