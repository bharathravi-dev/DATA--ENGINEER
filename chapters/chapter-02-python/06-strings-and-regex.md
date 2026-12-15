# 06: Strings & Regular Expressions

## What you'll learn
- The string methods you'll use for cleaning data
- Parsing delimited text and key=value logs
- Unicode, encodings and the dreaded `UnicodeDecodeError`
- Regular expressions (`re`): match, search, findall, sub, groups, named groups
- Validating and extracting data (emails, dates, ids) with regex

---

## 1. Essential string methods

```python
>>> s = "  Asha Kumar, Bangalore  "
>>> s.strip(), s.lstrip(), s.rstrip()
('Asha Kumar, Bangalore', 'Asha Kumar, Bangalore  ', '  Asha Kumar, Bangalore')
>>> "--DELIVERED--".strip("-")
'DELIVERED'
>>> "delivered".upper(), "DELIVERED".lower(), "asha kumar".title(), "hello".capitalize()
('DELIVERED', 'delivered', 'Asha Kumar', 'Hello')
>>> "Asha Kumar".replace("Kumar", "K.")
'Asha K.'
>>> "asha@co.com".split("@")
['asha', 'co.com']
>>> "2026-03-01".split("-", 1)                 # maxsplit
['2026', '03-01']
>>> "a,b,,c".split(",")                        # empty fields are kept
['a', 'b', '', 'c']
>>> "  many   spaces  here ".split()           # no argument: split on any whitespace, drop empties
['many', 'spaces', 'here']
>>> "asha@co.com".partition("@")               # always returns a 3-tuple
('asha', '@', 'co.com')
>>> "report_2026_03.csv".rsplit("_", 1)        # split from the right
['report_2026', '03.csv']
```

### Checking content
```python
>>> "60800".isdigit(), "12a".isdigit(), "-5".isdigit()
(True, False, False)
>>> "Asha".isalpha(), "ab12".isalnum(), "   ".isspace()
(True, True, True)
>>> "orders_2026.csv".endswith((".csv", ".csv.gz"))     # a tuple of options
True
>>> "DELIVERED".startswith("DEL")
True
>>> "co.com" in "asha@co.com"
True
>>> "asha@co.com".find("@"), "asha@co.com".find("#")    # -1 if not found (.index raises instead)
(4, -1)
>>> "banana".count("a")
3
```
⚠️ `"-5".isdigit()` is False and `"19.5".isdigit()` is False. To validate numbers, **try the conversion** and catch `ValueError` (file 08).

### Padding and joining
```python
>>> "7".zfill(3), "Asha".ljust(8, "."), "Asha".rjust(8)
('007', 'Asha....', '    Asha')
>>> ", ".join(["Asha", "Ravi", "Meena"])
'Asha, Ravi, Meena'
>>> ", ".join(str(x) for x in [1, 2, 3])        # join needs strings
'1, 2, 3'
```
**Performance tip:** build big strings with `"".join(list_of_parts)`, not `+=` in a loop.

---

## 2. Parsing text: real examples

### Key=value log lines
```python
>>> line = "2026-03-01 09:00:05 INFO  loaded rows=8 target=orders"
>>> date, time, level, *rest = line.split()
>>> level
'INFO'
>>> dict(part.split("=", 1) for part in rest if "=" in part)
{'rows': '8', 'target': 'orders'}
```

### A query string
```python
>>> from urllib.parse import parse_qs, urlparse
>>> url = "https://api.example.com/orders?page=2&status=DELIVERED&status=SHIPPED"
>>> parsed = urlparse(url)
>>> parsed.netloc, parsed.path
('api.example.com', '/orders')
>>> parse_qs(parsed.query)
{'page': ['2'], 'status': ['DELIVERED', 'SHIPPED']}
```

### Normalizing column names (very common)
```python
>>> raw_cols = [" Order ID", "Customer-Name", "amount (INR)", "Order Date "]
>>> import re
>>> [re.sub(r"[^a-z0-9]+", "_", c.strip().lower()).strip("_") for c in raw_cols]
['order_id', 'customer_name', 'amount_inr', 'order_date']
```

---

## 3. Unicode & encodings

- A Python `str` is **Unicode text** (any language: "நன்றி", "धन्यवाद", "😀").
- Files and networks carry **bytes**. **Encoding** converts text → bytes; **decoding** converts bytes → text.
- **UTF-8** is the standard. Always say it explicitly: `open(path, encoding="utf-8")`.

```python
>>> "₹".encode("utf-8")
b'\xe2\x82\xb9'
>>> b'\xe2\x82\xb9'.decode("utf-8")
'₹'
>>> len("₹"), len("₹".encode("utf-8"))        # 1 character, 3 bytes (remember MySQL LENGTH vs CHAR_LENGTH)
(1, 3)
```
**Errors you'll meet with source files:**
| Error | Cause | Fix |
|---|---|---|
| `UnicodeDecodeError: 'utf-8' codec can't decode byte 0x92` | The file is really Windows-1252 / Latin-1 (common in Excel exports) | `open(p, encoding="cp1252")`, or `errors="replace"` to keep going |
| A strange `ï»¿` or `﻿` at the start of the first column name | A UTF-8 **BOM** (byte order mark) from Excel | `encoding="utf-8-sig"` |
| `é` showing as `Ã©` ("mojibake") | Decoded with the wrong encoding | Decode with the right one |

```python
>>> "﻿order_id".lstrip("﻿")          # the BOM has to be stripped
'order_id'
>>> "Café".encode("utf-8").decode("latin-1")   # the wrong decoding produces mojibake
'CafÃ©'
```

---

## 4. Regular expressions (re)

A **regex** is a pattern language for matching text. Use it when string methods aren't enough: validating formats, extracting values, complex replacements.

### Pattern cheat sheet
| Pattern | Matches |
|---|---|
| `.` | any character except a newline |
| `\d` / `\D` | a digit / a non-digit |
| `\w` / `\W` | a word character `[A-Za-z0-9_]` / anything else |
| `\s` / `\S` | whitespace / non-whitespace |
| `[abc]`, `[a-z]`, `[^0-9]` | character sets; `^` inside means NOT |
| `^` / `$` | start / end of the string (or line, with `re.M`) |
| `*` / `+` / `?` | 0+ / 1+ / 0 or 1 |
| `{3}`, `{2,4}` | exactly 3 / 2 to 4 |
| `*?`, `+?` | non-greedy (as few as possible) |
| `( … )` | a capture group |
| `(?P<name> … )` | a named group |
| `(?: … )` | a non-capturing group |
| `a\|b` | a or b |
| `\b` | a word boundary |

**Always use raw strings** `r"..."` for patterns, so the backslashes aren't interpreted by Python.

### The main functions
```python
>>> import re
>>> re.match(r"\d{4}", "2026-03-01")          # match at the START only
<re.Match object; span=(0, 4), match='2026'>
>>> re.search(r"rows=(\d+)", "loaded rows=8 target=orders").group(1)   # first match ANYWHERE
'8'
>>> re.findall(r"\d+", "order 7 has 3 items worth 7000")              # all matches
['7', '3', '7000']
>>> re.sub(r"\s+", " ", "too    many     spaces")                       # replace
'too many spaces'
>>> re.split(r"[;,|]", "a,b;c|d")                                       # split on several delimiters
['a', 'b', 'c', 'd']
>>> re.fullmatch(r"\d{4}-\d{2}-\d{2}", "2026-03-01") is not None        # the WHOLE string must match
True
>>> re.fullmatch(r"\d{4}-\d{2}-\d{2}", "25/03/2026") is None
True
```

### Groups and named groups: extracting structure
```python
>>> log = "2026-03-01 09:00:02 WARNING bad amount order_id=11 value=12a"
>>> pattern = re.compile(r"^(?P<date>\S+) (?P<time>\S+) (?P<level>\w+)\s+(?P<msg>.*)$")
>>> m = pattern.match(log)
>>> m.group("level"), m.group("msg")
('WARNING', 'bad amount order_id=11 value=12a')
>>> m.groupdict()["date"]
'2026-03-01'
>>> re.findall(r"(\w+)=(\S+)", log)             # several groups → a list of tuples
[('order_id', '11'), ('value', '12a')]
```
`re.compile` once, then reuse it in loops. Python caches patterns anyway, but compiling makes the intent clear and keeps the pattern in one place.

### Flags
```python
>>> re.findall(r"delivered", "DELIVERED, Delivered, delivered", flags=re.IGNORECASE)
['DELIVERED', 'Delivered', 'delivered']
```

### Greedy vs non-greedy
```python
>>> html = "<b>Asha</b> and <b>Ravi</b>"
>>> re.findall(r"<b>(.*)</b>", html)      # greedy: grabs as much as possible
['Asha</b> and <b>Ravi']
>>> re.findall(r"<b>(.*?)</b>", html)     # non-greedy
['Asha', 'Ravi']
```

### Practical validators
```python
>>> EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
>>> [bool(EMAIL.match(e)) for e in ["asha@co.com", "bad@", "x.y+tag@mail.co.in"]]
[True, False, True]
>>> PAN = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")             # Indian PAN format
>>> bool(PAN.match("ABCDE1234F")), bool(PAN.match("ABC123"))
(True, False)
>>> def mask_email(e):
...     return re.sub(r"(^.).*(@.*$)", r"\1***\2", e)       # \1, \2 = backreferences to the groups
...
>>> mask_email("asha@co.com")
'a***@co.com'
```
> Don't over-engineer regexes. A "perfect" email regex is enormous. Validate the format roughly, and let the system that actually sends the email do the real check.

---

## In PySpark
| Python | PySpark |
|---|---|
| `s.strip().upper()` | `F.upper(F.trim("col"))` |
| `s.split(",")` | `F.split("col", ",")` |
| `re.search(r"rows=(\d+)", s).group(1)` | `F.regexp_extract("col", r"rows=(\d+)", 1)` |
| `re.sub(p, r, s)` | `F.regexp_replace("col", p, r)` |
| `re.fullmatch(...)` | `F.col("col").rlike("^…$")` |
| Normalizing column names | `df.toDF(*[normalize(c) for c in df.columns])` |

## Common mistakes
1. Forgetting that strings are immutable: `s.strip()` alone does nothing; you need `s = s.strip()`
2. Not using raw strings for regex (`"\d"` vs `r"\d"`)
3. `re.match` when you meant `re.search` (match only checks the start)
4. Greedy `.*` swallowing too much
5. Not specifying `encoding=` when opening files
6. Using `isdigit()` to validate negative or decimal numbers

## Interview questions
1. `split()` vs `split(" ")`?
2. `re.match` vs `re.search` vs `re.fullmatch`?
3. Greedy vs non-greedy matching?
4. How do you reverse a string? Check whether it's a palindrome?
5. What is a UnicodeDecodeError, and how do you fix it?
6. How would you extract all the numbers from a string?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#06-strings-and-regex))
1. Check whether "Madam" is a palindrome, ignoring case.
2. Count the words in a sentence, ignoring punctuation and case: `"Data, data everywhere! Not a byte to eat."`
3. From `practice-data/app.log`, extract every `order_id` value that appears on a WARNING line.
4. Convert `"orderDate"`, `"customerID"`, `"totalAmountINR"` to snake_case.
5. Validate dates in `YYYY-MM-DD` format with a regex, then explain why a regex alone isn't enough (hint: `2026-02-30`).
6. Mask all but the last 4 digits of the card number `"4111111111111111"`.

**Next:** [07-files-and-data-formats.md](07-files-and-data-formats.md)
