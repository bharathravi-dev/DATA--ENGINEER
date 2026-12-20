# 20: Solutions

> ⚠️ **Try each question yourself first.** There's usually more than one correct solution; if yours gives the same result and is readable, it's correct.
> Run the examples from the `chapter-02-python/` folder. Solutions in `>>>` form show exactly what Python prints. Some write into an `output/` folder.

**Contents:** [Try-it-yourself solutions (files 01–17)](#try-it-yourself-solutions) · [Exercise solutions](#exercise-solutions) · [Predict-the-output answers](#predict-the-output-answers)

---

# Try-it-yourself solutions

## 01 Why Python and Setup
1. `python3 -m venv .venv && source .venv/bin/activate && pip install requests && pip freeze > requirements.txt`. The file lists `requests==x.y.z` **plus its dependencies** (`certifi`, `charset-normalizer`, `idna`, `urllib3`) with exact versions.
2. From the chapter folder it works. From inside `practice-data/` you get `FileNotFoundError: practice-data/orders.csv`, because **relative paths are resolved against the current working directory, not the script's location**. Fix: build the path from the script's own folder: `Path(__file__).parent / "practice-data" / "orders.csv"`.
3. `undefined_name` → `NameError`; `"5" + 5` → `TypeError`; `int("x")` → `ValueError`; `{}["k"]` → `KeyError`; `[][0]` → `IndexError`.

## 02 Basics Variables Types Operators
```python
>>> amount_str = " 60,800 "
>>> int(amount_str.strip().replace(",", ""))
60800
>>> order_id, amount, status = 7, 7000, "shipped"
>>> f"Order {order_id} | ₹{amount:,.2f} | {status.upper()}"
'Order 7 | ₹7,000.00 | SHIPPED'
>>> for n in range(1, 11):
...     print(n, "even" if n % 2 == 0 else "odd")
...
1 odd
2 even
3 odd
4 even
5 odd
6 even
7 odd
8 even
9 odd
10 even
>>> bool("False")          # any NON-EMPTY string is truthy; the text inside doesn't matter
True
>>> amount, status = 19000, "DELIVERED"
>>> 10000 <= amount <= 50000 and status in ("DELIVERED", "SHIPPED")
True
```

## 03 Control Flow and Comprehensions
```python
>>> for n in range(1, 16):
...     print("FizzBuzz" if n % 15 == 0 else "Fizz" if n % 3 == 0 else "Buzz" if n % 5 == 0 else n)
...
1
2
Fizz
4
Buzz
Fizz
7
8
Fizz
Buzz
11
Fizz
13
14
FizzBuzz
>>> amounts = [60800, 800, 12000, 7000, 19000, 60800, 7000, 12800]
>>> sorted({a for a in amounts if a > 10000}, reverse=True)
[60800, 19000, 12800, 12000]
>>> header = ["order_id", "amount"]
>>> rows = [["1", "60800"], ["2", "800"]]
>>> [dict(zip(header, r)) for r in rows]
[{'order_id': '1', 'amount': '60800'}, {'order_id': '2', 'amount': '800'}]
>>> sum(1 for ch in "data engineering" if ch in "aeiou")
7
>>> wait = 1
>>> while wait <= 30:
...     print(wait)
...     wait *= 2
...
1
2
4
8
16
```

## 04 Data Structures
```python
>>> from collections import Counter, defaultdict
>>> words = "the quick brown fox jumps over the lazy dog the end".split()
>>> Counter(words).most_common(2)          # ties keep their first-seen order
[('the', 3), ('quick', 1)]
>>> by_dept = defaultdict(list)
>>> for name, dept in [("Asha", 1), ("Ravi", 1), ("Priya", 2), ("Suresh", 3), ("Meena", 1)]:
...     by_dept[dept].append(name)
...
>>> dict(by_dept)
{1: ['Asha', 'Ravi', 'Meena'], 2: ['Priya'], 3: ['Suresh']}
>>> jan, feb = {1, 2, 3, 4}, {2, 4, 5}
>>> sorted(jan & feb), sorted(jan - feb), sorted(feb - jan)     # retained, churned, new
([2, 4], [1, 3], [5])
>>> def second_highest(values):
...     first = second = None                  # one pass, O(n), no sorting
...     for v in values:
...         if first is None or v > first:
...             first, second = v, first
...         elif v != first and (second is None or v > second):
...             second = v
...     return second
...
>>> second_highest([150000, 120000, 120000, 110000, 90000])
120000
>>> def deep_get(d, path, default=None):
...     current = d
...     for key in path.split("."):
...         if not isinstance(current, dict) or key not in current:
...             return default
...         current = current[key]
...     return current
...
>>> c = {"address": {"city": "Bangalore"}}
>>> deep_get(c, "address.city"), deep_get(c, "address.pincode", "n/a"), deep_get(c, "a.b.c")
('Bangalore', 'n/a', None)
>>> orders = [{"customer": 1, "amount": 60800}, {"customer": 2, "amount": 800},
...           {"customer": 1, "amount": 12000}, {"customer": 3, "amount": 12800},
...           {"customer": 1, "amount": 7000},  {"customer": 2, "amount": 19000}]
>>> stats = {}
>>> for o in orders:
...     s = stats.setdefault(o["customer"], {"orders": 0, "total": 0, "max": 0})
...     s["orders"] += 1
...     s["total"] += o["amount"]
...     s["max"] = max(s["max"], o["amount"])
...
>>> stats
{1: {'orders': 3, 'total': 79800, 'max': 60800}, 2: {'orders': 2, 'total': 19800, 'max': 19000}, 3: {'orders': 1, 'total': 12800, 'max': 12800}}
```

## 05 Functions
```python
>>> def safe_divide(a, b, default=0.0):
...     try:
...         return a / b
...     except ZeroDivisionError:
...         return default
...
>>> safe_divide(10, 4), safe_divide(10, 0), safe_divide(10, 0, default=None)
(2.5, 0.0, None)
>>> def summarize(*amounts):
...     if not amounts:
...         return {"count": 0, "total": 0, "min": None, "max": None, "avg": None}
...     total = sum(amounts)
...     return {"count": len(amounts), "total": total, "min": min(amounts),
...             "max": max(amounts), "avg": round(total / len(amounts), 2)}
...
>>> summarize(60800, 800, 12000)
{'count': 3, 'total': 73600, 'min': 800, 'max': 60800, 'avg': 24533.33}
>>> summarize()
{'count': 0, 'total': 0, 'min': None, 'max': None, 'avg': None}
>>> def make_validator(required_fields):
...     def missing(record):
...         return [f for f in required_fields if record.get(f) in (None, "")]
...     return missing
...
>>> check = make_validator(["order_id", "amount", "status"])
>>> check({"order_id": 1, "amount": ""})
['amount', 'status']
>>> emps = [("Asha", 1, 150000), ("Ravi", 1, 120000), ("Priya", 2, 110000)]
>>> sorted(emps, key=lambda e: (e[1], -e[2]))
[('Asha', 1, 150000), ('Ravi', 1, 120000), ('Priya', 2, 110000)]
>>> from functools import reduce
>>> import operator
>>> reduce(operator.mul, [1, 2, 3, 4, 5])
120
>>> def add_row(row, rows=None):          # fix: None default, create the list inside
...     rows = [] if rows is None else rows
...     rows.append(row)
...     return rows
...
>>> add_row("a"), add_row("b")
(['a'], ['b'])
```

## 06 Strings and Regex
```python
>>> import re
>>> from collections import Counter
>>> s = "Madam".lower()
>>> s == s[::-1]
True
>>> text = "Data, data everywhere! Not a byte to eat."
>>> words = re.findall(r"[a-z]+", text.lower())
>>> len(words), Counter(words).most_common(1)
(8, [('data', 2)])
>>> ids = []
>>> with open("practice-data/app.log", encoding="utf-8") as f:
...     for line in f:
...         if " WARNING " in line:
...             m = re.search(r"order_id=(\d+)", line)
...             if m:
...                 ids.append(m.group(1))
...
>>> ids
['11', '10']
>>> def to_snake(name):
...     name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)     # an acronym followed by a word: HTTPResponse → HTTP_Response
...     name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)        # camelCase boundaries
...     return name.lower()
...
>>> [to_snake(n) for n in ["orderDate", "customerID", "totalAmountINR", "HTTPResponse"]]
['order_date', 'customer_id', 'total_amount_inr', 'http_response']
>>> from datetime import date
>>> raw = "2026-02-30"
>>> bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw))          # the regex says the format is fine…
True
>>> try:
...     date.fromisoformat(raw)                           # …but February has no 30th: parse to be sure
... except ValueError as e:
...     print("invalid:", e)
...
invalid: day is out of range for month
>>> card = "4111111111111111"
>>> "*" * (len(card) - 4) + card[-4:]
'************1111'
```

## 07 Files and Data Formats
```python
>>> import csv, json
>>> from collections import defaultdict, Counter
>>> from pathlib import Path
>>> Path("output").mkdir(exist_ok=True)
>>> prices = defaultdict(list)
>>> with open("practice-data/products.csv", newline="", encoding="utf-8") as f:
...     for r in csv.DictReader(f):
...         prices[r["category"]].append(int(r["price"]))
...
>>> {cat: sum(v) / len(v) for cat, v in prices.items()}
{'Electronics': 30400.0, 'Furniture': 9500.0}
>>> customers = json.load(open("practice-data/customers.json", encoding="utf-8"))
>>> with open("output/customers_flat.csv", "w", newline="", encoding="utf-8") as f:
...     w = csv.DictWriter(f, fieldnames=["customer_id", "name", "city", "pincode", "tags"])
...     _ = w.writeheader()
...     for c in customers:
...         addr = c.get("address") or {}
...         _ = w.writerow({"customer_id": c["customer_id"], "name": c["name"], "city": addr.get("city"),
...                     "pincode": addr.get("pincode"), "tags": "|".join(c.get("tags", []))})
...
>>> open("output/customers_flat.csv", encoding="utf-8").read().splitlines()[:3]
['customer_id,name,city,pincode,tags', '1,Anil,Bangalore,560001,premium', '2,Bhavna,Mumbai,400001,premium|early-adopter']
>>> per_user, bad_lines = Counter(), []
>>> with open("practice-data/events.jsonl", encoding="utf-8") as f:
...     for n, line in enumerate(f, start=1):
...         try:
...             per_user[json.loads(line)["user_id"]] += 1
...         except json.JSONDecodeError:
...             bad_lines.append(n)
...
>>> per_user, bad_lines
(Counter({1: 5, 2: 4}), [8])
>>> records = []
>>> for p in sorted(Path("practice-data").glob("api_orders_page*.json")):
...     records.extend(json.loads(p.read_text(encoding="utf-8"))["data"])
...
>>> with open("output/all_orders.jsonl", "w", encoding="utf-8") as f:
...     f.writelines(json.dumps(r) + "\n" for r in records)
...
>>> sum(1 for _ in open("output/all_orders.jsonl", encoding="utf-8"))
8
>>> def file_summary(path):
...     with open(path, newline="", encoding="utf-8") as f:
...         reader = csv.DictReader(f)
...         empty = {c: 0 for c in reader.fieldnames}
...         rows = 0
...         for row in reader:
...             rows += 1
...             for col, val in row.items():
...                 if val is None or not val.strip():
...                     empty[col] += 1
...     return {"rows": rows, "columns": list(empty), "empty_values": empty}
...
>>> file_summary("practice-data/orders.csv")
{'rows': 12, 'columns': ['order_id', 'customer_id', 'order_date', 'amount', 'status'], 'empty_values': {'order_id': 0, 'customer_id': 0, 'order_date': 0, 'amount': 1, 'status': 0}}
```

## 08 Errors and Logging
```python
>>> def safe_int(value, default=None):
...     try:
...         return int(str(value).strip())
...     except (TypeError, ValueError):
...         return default
...
>>> [safe_int(v) for v in [None, "", "12a", " 42 ", 7]]
[None, None, None, 42, 7]
>>> import json
>>> class ConfigError(Exception):
...     pass
...
>>> def load_json(path):
...     try:
...         with open(path, encoding="utf-8") as f:
...             return json.load(f)
...     except FileNotFoundError as e:
...         raise ConfigError(f"config file not found: {path}") from e
...     except json.JSONDecodeError as e:
...         raise ConfigError(f"invalid JSON in {path}: line {e.lineno}") from e
...
>>> load_json("practice-data/missing.json")
Traceback (most recent call last):
  ...
ConfigError: config file not found: practice-data/missing.json
>>> load_json("practice-data/events.jsonl")          # several JSON documents in one file = invalid as a single JSON document
Traceback (most recent call last):
  ...
ConfigError: invalid JSON in practice-data/events.jsonl: line 2
>>> from collections import Counter
>>> levels, errors = Counter(), []
>>> with open("practice-data/app.log", encoding="utf-8") as f:
...     for line in f:
...         level = line.split()[2]
...         levels[level] += 1
...         if level == "ERROR":
...             errors.append(line.strip())
...
>>> dict(levels)
{'INFO': 4, 'WARNING': 2, 'ERROR': 1}
>>> errors
['2026-03-01 09:00:03 ERROR db connection failed attempt=1']
>>> import logging, sys, time
>>> logging.basicConfig(level=logging.INFO, stream=sys.stdout, force=True, format="%(levelname)s %(message)s")
>>> log = logging.getLogger("retry")
>>> def retry_connection(func, attempts=3, delay=0.0):
...     for attempt in range(1, attempts + 1):
...         try:
...             return func()
...         except ConnectionError as e:
...             if attempt == attempts:
...                 raise
...             log.warning("attempt %d/%d failed: %s", attempt, attempts, e)
...             time.sleep(delay * 2 ** (attempt - 1))
...
>>> calls = iter([ConnectionError("reset"), ConnectionError("reset"), "ok"])
>>> def flaky():
...     result = next(calls)
...     if isinstance(result, Exception):
...         raise result
...     return result
...
>>> retry_connection(flaky)
WARNING attempt 1/3 failed: reset
WARNING attempt 2/3 failed: reset
'ok'
>>> import csv
>>> VALID = {"DELIVERED", "SHIPPED", "CANCELLED", "PENDING"}
>>> def clean_row(row):
...     amount = row["amount"].strip()
...     status = row["status"].strip().upper()
...     if not amount:
...         raise ValueError("amount is empty")
...     if status not in VALID:
...         raise ValueError(f"unknown status {status!r}")
...     return {"order_id": int(row["order_id"]), "amount": int(amount), "status": status}
...
>>> good, rejects = [], []
>>> with open("practice-data/orders.csv", newline="", encoding="utf-8") as f:
...     for row in csv.DictReader(f):
...         try:
...             good.append(clean_row(row))
...         except ValueError as e:
...             rejects.append((row["order_id"], str(e)))
...
>>> rate = len(rejects) / (len(good) + len(rejects))
>>> if rate > 0.25:
...     raise RuntimeError(f"reject rate {rate:.0%} too high")
...
>>> len(good), rejects, f"{rate:.1%}"
(10, [('9', 'amount is empty'), ('11', "invalid literal for int() with base 10: '12a'")], '16.7%')
```

## 09 OOP and Dataclasses
```python
>>> class BankAccount:
...     def __init__(self, owner, balance=0):
...         self.owner = owner
...         self._balance = balance
...     @property
...     def balance(self):
...         return self._balance
...     def deposit(self, amount):
...         if amount <= 0:
...             raise ValueError("deposit must be positive")
...         self._balance += amount
...     def withdraw(self, amount):
...         if amount > self._balance:
...             raise ValueError(f"insufficient funds: balance {self._balance}, requested {amount}")
...         self._balance -= amount
...
>>> acct = BankAccount("Asha", 1000)
>>> acct.deposit(500); acct.withdraw(300); acct.balance
1200
>>> acct.withdraw(5000)
Traceback (most recent call last):
  ...
ValueError: insufficient funds: balance 1200, requested 5000
>>> import csv
>>> from dataclasses import dataclass
>>> @dataclass
... class Product:
...     product_id: int
...     name: str
...     category: str
...     price: int
...     @classmethod
...     def from_row(cls, r):
...         return cls(int(r["product_id"]), r["product_name"], r["category"], int(r["price"]))
...
>>> with open("practice-data/products.csv", newline="", encoding="utf-8") as f:
...     products = [Product.from_row(r) for r in csv.DictReader(f)]
...
>>> products[0]
Product(product_id=1, name='Laptop', category='Electronics', price=60000)
>>> [p.name for p in sorted(products, key=lambda p: p.price, reverse=True)]
['Laptop', 'Desk', 'Chair', 'Mouse']
>>> from abc import ABC, abstractmethod
>>> class Loader(ABC):
...     @abstractmethod
...     def load(self, rows) -> int: ...
...
>>> class PrintLoader(Loader):
...     def load(self, rows):
...         for r in rows:
...             print(r)
...         return len(rows)
...
>>> class CsvLoader(Loader):
...     def __init__(self, path):
...         self.path = path
...     def load(self, rows):
...         with open(self.path, "w", newline="", encoding="utf-8") as f:
...             w = csv.DictWriter(f, fieldnames=list(rows[0]))
...             w.writeheader()
...             w.writerows(rows)
...         return len(rows)
...
>>> rows = [{"id": 1, "v": "a"}, {"id": 2, "v": "b"}]
>>> PrintLoader().load(rows)
{'id': 1, 'v': 'a'}
{'id': 2, 'v': 'b'}
2
>>> CsvLoader("output/loader_test.csv").load(rows)
2
>>> @dataclass(frozen=True)
... class Customer:
...     customer_id: int
...     name: str
...     def __post_init__(self):
...         if not self.name.strip():
...             raise ValueError("name must not be empty")
...
>>> Customer(1, "Anil")
Customer(customer_id=1, name='Anil')
>>> Customer(2, "  ")
Traceback (most recent call last):
  ...
ValueError: name must not be empty
```

## 10 Generators Decorators Context Managers
```python
>>> import json, csv, os, functools
>>> from contextlib import contextmanager
>>> def read_jsonl(path, stats):
...     """Yield parsed records; count the bad lines in stats["bad"]."""
...     stats.setdefault("bad", 0)
...     with open(path, encoding="utf-8") as f:
...         for line in f:
...             try:
...                 yield json.loads(line)
...             except json.JSONDecodeError:
...                 stats["bad"] += 1
...
>>> stats = {}
>>> sum(1 for _ in read_jsonl("practice-data/events.jsonl", stats)), stats
(9, {'bad': 1})
>>> def chunked(iterable, size):
...     batch = []
...     for item in iterable:
...         batch.append(item)
...         if len(batch) == size:
...             yield batch
...             batch = []
...     if batch:
...         yield batch
...
>>> list(chunked(range(10), 4))
[[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]
>>> def log_calls(func):
...     @functools.wraps(func)
...     def wrapper(*args, **kwargs):
...         result = func(*args, **kwargs)
...         print(f"{func.__name__}(args={args}, kwargs={kwargs}) -> {result!r}")
...         return result
...     return wrapper
...
>>> @log_calls
... def add(a, b=0):
...     return a + b
...
>>> _ = add(2, b=3)
add(args=(2,), kwargs={'b': 3}) -> 5
>>> @contextmanager
... def change_dir(path):
...     old = os.getcwd()
...     os.chdir(path)
...     try:
...         yield
...     finally:
...         os.chdir(old)              # always restore, even if the block fails
...
>>> start = os.getcwd()
>>> with change_dir("practice-data"):
...     os.path.exists("orders.csv")
...
True
>>> os.getcwd() == start
True
>>> def rows(path):
...     with open(path, newline="", encoding="utf-8") as f:
...         yield from csv.DictReader(f)
...
>>> def valid(rs):
...     return (r for r in rs if r["amount"].strip().isdigit())
...
>>> def unique(rs):
...     seen = set()
...     for r in rs:
...         if r["order_id"] not in seen:
...             seen.add(r["order_id"])
...             yield r
...
>>> totals = {}
>>> for r in unique(valid(rows("practice-data/orders.csv"))):     # no full list is ever built
...     s = r["status"].strip().upper()
...     totals[s] = totals.get(s, 0) + int(r["amount"])
...
>>> totals                     # includes order 10 (1500): we didn't validate dates here
{'DELIVERED': 167700, 'CANCELLED': 7000, 'SHIPPED': 7000}
```

## 11 Modules Packages Config CLI
**1. Package layout**
```
myetl/
├── __init__.py          # empty
├── cleaning.py          # def clean_status(s): return s.strip().upper()
└── main.py              # from myetl.cleaning import clean_status
                         # if __name__ == "__main__": print(clean_status("  shipped "))
```
Run `python -m myetl.main` from the folder **containing** `myetl/` → `SHIPPED`.

```python
>>> import json, os
>>> def load_config(path, env=None, prefix="ETL_"):
...     env = os.environ if env is None else env
...     cfg = {"batch_size": 1000, "log_level": "INFO"}                 # defaults
...     with open(path, encoding="utf-8") as f:
...         cfg.update(json.load(f))                                    # file
...     for key, value in env.items():                                  # env vars win
...         if key.startswith(prefix):
...             name = key[len(prefix):].lower()
...             cfg[name] = int(value) if value.isdigit() else value
...     return cfg
...
>>> with open("output/cfg.json", "w") as f:
...     json.dump({"batch_size": 2000, "input": "orders.csv"}, f)
...
>>> load_config("output/cfg.json", env={"ETL_BATCH_SIZE": "500", "ETL_LOG_LEVEL": "DEBUG", "HOME": "/x"})
{'batch_size': 500, 'log_level': 'DEBUG', 'input': 'orders.csv'}
>>> import argparse
>>> from datetime import date, timedelta
>>> p = argparse.ArgumentParser()
>>> _ = p.add_argument("--start-date", type=date.fromisoformat, required=True)
>>> _ = p.add_argument("--end-date", type=date.fromisoformat, required=True)
>>> args = p.parse_args(["--start-date", "2026-03-01", "--end-date", "2026-03-03"])
>>> d = args.start_date
>>> while d <= args.end_date:
...     print("processing", d)
...     d += timedelta(days=1)
...
processing 2026-03-01
processing 2026-03-02
processing 2026-03-03
>>> def env_bool(name, default=False, env=None):
...     env = os.environ if env is None else env
...     value = env.get(name)
...     if value is None:
...         return default
...     v = value.strip().lower()
...     if v in {"1", "true", "yes", "y", "on"}:
...         return True
...     if v in {"0", "false", "no", "n", "off", ""}:
...         return False
...     raise ValueError(f"{name}={value!r} is not a boolean")
...
>>> e = {"A": "True", "B": "0", "C": "no"}
>>> env_bool("A", env=e), env_bool("B", env=e), env_bool("C", env=e), env_bool("MISSING", env=e)
(True, False, False, False)
```

## 12 Datetime and Timezones
```python
>>> import csv, json
>>> from collections import Counter, defaultdict
>>> from datetime import date, datetime, timedelta, timezone
>>> from zoneinfo import ZoneInfo
>>> def parse_date(raw, formats=("%Y-%m-%d", "%d/%m/%Y")):
...     for fmt in formats:
...         try:
...             return datetime.strptime(raw.strip(), fmt).date()
...         except ValueError:
...             pass
...     raise ValueError(f"bad date {raw!r}")
...
>>> with open("practice-data/orders.csv", newline="", encoding="utf-8") as f:
...     months = Counter(parse_date(r["order_date"]).strftime("%Y-%m") for r in csv.DictReader(f))
...
>>> sorted(months.items())
[('2026-01', 2), ('2026-02', 3), ('2026-03', 7)]
>>> events = defaultdict(list)
>>> for line in open("practice-data/events.jsonl", encoding="utf-8"):
...     try:
...         e = json.loads(line)
...     except json.JSONDecodeError:
...         continue
...     events[e["user_id"]].append(datetime.fromisoformat(e["ts"].replace("Z", "+00:00")))
...
>>> {u: [(b - a).total_seconds() / 60 for a, b in zip(sorted(ts), sorted(ts)[1:])] for u, ts in sorted(events.items())}
{1: [5.0, 2.0, 43.0, 2.0], 2: [10.0, 31.0, 4.0]}
>>> def business_days_between(start, end):
...     return sum(1 for n in range((end - start).days + 1) if (start + timedelta(days=n)).weekday() < 5)
...
>>> business_days_between(date(2026, 3, 2), date(2026, 3, 13))      # Mon 2 Mar → Fri 13 Mar
10
>>> ts = datetime.fromisoformat("2026-03-01T22:30:00+00:00")
>>> ist = ts.astimezone(ZoneInfo("Asia/Kolkata"))
>>> ist.isoformat(), ist.date()
('2026-03-02T04:00:00+05:30', datetime.date(2026, 3, 2))
>>> def previous_partitions(run_date, days=7):
...     return [f"orders/dt={run_date - timedelta(days=n):%Y-%m-%d}/" for n in range(1, days + 1)]
...
>>> previous_partitions(date(2026, 3, 8))
['orders/dt=2026-03-07/', 'orders/dt=2026-03-06/', 'orders/dt=2026-03-05/', 'orders/dt=2026-03-04/', 'orders/dt=2026-03-03/', 'orders/dt=2026-03-02/', 'orders/dt=2026-03-01/']
```

## 13 APIs with Requests
```python
>>> import json
>>> from collections import defaultdict
>>> def fetch_page_from_file(page):
...     with open(f"practice-data/api_orders_page{page}.json", encoding="utf-8") as f:
...         return json.load(f)
...
>>> def paginate(fetch_page, start_page=1, max_pages=1000):
...     page = start_page
...     while page <= max_pages:
...         body = fetch_page(page)
...         if not body.get("data"):
...             break
...         yield from body["data"]
...         if page >= body.get("total_pages", page):
...             break
...         page += 1
...
>>> totals = defaultdict(int)
>>> for o in paginate(fetch_page_from_file):
...     totals[o["status"]] += o["amount"]
...
>>> dict(totals)
{'DELIVERED': 166200, 'CANCELLED': 7000, 'SHIPPED': 7000}
>>> def paginate_offset(fetch, limit):
...     offset = 0
...     while True:
...         batch = fetch(offset, limit)
...         yield from batch
...         if len(batch) < limit:          # a short page means it's the last one
...             break
...         offset += limit
...
>>> data = list(range(1, 11))
>>> list(paginate_offset(lambda off, lim: data[off:off + lim], limit=4))
[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
>>> def should_retry(status_code):
...     return status_code == 429 or 500 <= status_code <= 599
...
>>> [should_retry(c) for c in (200, 400, 401, 404, 429, 500, 503)]
[False, False, False, False, True, True, True]
>>> import gzip
>>> from datetime import datetime, timezone
>>> from pathlib import Path
>>> def land_raw(records, source, run_ts, root="output/lake/bronze"):
...     folder = Path(root) / source / f"ingest_date={run_ts:%Y-%m-%d}"
...     folder.mkdir(parents=True, exist_ok=True)
...     path = folder / f"{source}_{run_ts:%Y%m%dT%H%M%S}.jsonl.gz"
...     with gzip.open(path, "wt", encoding="utf-8") as f:
...         for rec in records:
...             f.write(json.dumps({**rec, "_ingested_at": run_ts.isoformat()}) + "\n")
...     manifest = {"file": path.name, "records": len(records), "run_ts": run_ts.isoformat()}
...     (folder / "_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
...     return path
...
>>> p = land_raw(list(paginate(fetch_page_from_file)), "shop_orders", datetime(2026, 3, 2, 1, 30, tzinfo=timezone.utc))
>>> json.loads((p.parent / "_manifest.json").read_text())
{'file': 'shop_orders_20260302T013000.jsonl.gz', 'records': 8, 'run_ts': '2026-03-02T01:30:00+00:00'}
```
**3. (Network)**
```python
import json, requests
from collections import Counter
todos = requests.get("https://jsonplaceholder.typicode.com/todos", timeout=30)
todos.raise_for_status()
data = todos.json()
counts = Counter((t["userId"], "completed" if t["completed"] else "pending") for t in data)
with open("output/todos_raw.jsonl", "w", encoding="utf-8") as f:
    f.writelines(json.dumps(t) + "\n" for t in data)
print(counts.most_common(4))
```

## 14 Databases from Python
```python
>>> import csv, sqlite3
>>> from datetime import date
>>> from pathlib import Path
>>> db = Path("output/shop.db")
>>> db.unlink(missing_ok=True)                       # start fresh on every run
>>> conn = sqlite3.connect(db)
>>> _ = conn.executescript("""
... CREATE TABLE products (product_id INTEGER PRIMARY KEY, product_name TEXT, category TEXT, price INTEGER);
... CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT, amount INTEGER, status TEXT);
... """)
>>> with open("practice-data/products.csv", newline="", encoding="utf-8") as f:
...     _ = conn.executemany("INSERT INTO products VALUES (:product_id, :product_name, :category, :price)", csv.DictReader(f))
...
>>> def valid_orders(path):
...     with open(path, newline="", encoding="utf-8") as f:
...         for r in csv.DictReader(f):
...             try:
...                 yield (int(r["order_id"]), int(r["customer_id"]),
...                        date.fromisoformat(r["order_date"]).isoformat(),
...                        int(r["amount"]), r["status"].strip().upper())
...             except ValueError:
...                 continue                         # skip the bad rows (the mini project quarantines them instead)
...
>>> UPSERT = """INSERT INTO orders VALUES (?, ?, ?, ?, ?)
...             ON CONFLICT(order_id) DO UPDATE SET amount = excluded.amount, status = excluded.status"""
>>> def upsert_orders(conn, rows):
...     with conn:
...         conn.executemany(UPSERT, rows)
...
>>> upsert_orders(conn, valid_orders("practice-data/orders.csv"))
>>> upsert_orders(conn, valid_orders("practice-data/orders.csv"))       # twice: still idempotent
>>> conn.execute("SELECT COUNT(*) FROM orders").fetchone()
(8,)
>>> conn.execute("SELECT status, SUM(amount) FROM orders GROUP BY status ORDER BY status").fetchall()
[('CANCELLED', 7000), ('DELIVERED', 166200), ('SHIPPED', 7000)]
>>> def run_query(conn, sql, params=()):
...     cur = conn.execute(sql, params)
...     cols = [c[0] for c in cur.description]
...     return [dict(zip(cols, row)) for row in cur.fetchall()]
...
>>> run_query(conn, "SELECT product_name, price FROM products WHERE price > ? ORDER BY price DESC", (10000,))
[{'product_name': 'Laptop', 'price': 60000}, {'product_name': 'Desk', 'price': 12000}]
>>> _ = conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
>>> try:
...     with conn:
...         conn.executemany("INSERT INTO t VALUES (?)", [(1,), (2,), (1,)])    # the 3rd row violates the PK
... except sqlite3.IntegrityError as e:
...     print("rolled back:", e)
...
rolled back: UNIQUE constraint failed: t.id
>>> conn.execute("SELECT COUNT(*) FROM t").fetchone()
(0,)
>>> conn.close()
```
**5.** A table name can't be a bind parameter, so `f"SELECT * FROM {table}"` is acceptable **only when `table` comes from your own code or config and is checked against an allow-list** (`if table not in {"orders", "products"}: raise ValueError`). A **value** like `name` usually comes from data or users. Formatting it into SQL allows injection and breaks on quotes (`O'Brien`), so always use `WHERE name = ?` with parameters.

## 15 Pandas Essentials
*(Needs pandas; not run in this environment. Check your output against the cleaned numbers in [15-pandas-essentials.md](15-pandas-essentials.md).)*
```python
import pandas as pd, json

# 1. Monthly revenue of non-cancelled orders
df = pd.read_csv("practice-data/orders.csv", dtype=str)
df["status"] = df["status"].str.strip().str.upper()
df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
df["order_date"] = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")
clean = (df.dropna(subset=["amount", "order_date"])
           .drop_duplicates(subset=["order_id"], keep="last")
           .astype({"order_id": int, "customer_id": int, "amount": int}))
monthly = (clean[clean["status"] != "CANCELLED"]
           .groupby(clean["order_date"].dt.to_period("M"))["amount"].sum())
print(monthly)          # 2026-01 61600 · 2026-02 31000 · 2026-03 80600

# 2. Customers per city
cust = pd.json_normalize(json.load(open("practice-data/customers.json")))
print(cust["address.city"].value_counts())     # one customer in each of the 5 cities

# 3. Revenue per city
joined = clean.merge(cust[["customer_id", "address.city"]], on="customer_id", how="left", validate="many_to_one")
print(joined.groupby("address.city")["amount"].sum().sort_values(ascending=False))
# Bangalore 79800 · Hyderabad 60800 · Chennai 19800 · Mumbai 19800  (all statuses)

# 4. Order sequence and days since the previous order
clean = clean.sort_values(["customer_id", "order_date"])
clean["order_seq"] = clean.groupby("customer_id").cumcount() + 1
clean["days_since_prev_order"] = clean.groupby("customer_id")["order_date"].diff().dt.days

# 5. PySpark versions (run them in the course)
# from pyspark.sql import functions as F
# orders = spark.read.option("header", True).csv("orders.csv")
# clean = (orders.withColumn("status", F.upper(F.trim("status")))
#                .withColumn("amount", F.expr("try_cast(amount AS INT)"))
#                .withColumn("order_date", F.to_date("order_date", "yyyy-MM-dd"))
#                .dropna(subset=["amount", "order_date"]).dropDuplicates(["order_id"]))
# clean.filter("status <> 'CANCELLED'").groupBy(F.date_format("order_date", "yyyy-MM").alias("month")) \
#      .agg(F.sum("amount").alias("revenue")).orderBy("month").show()
# clean.join(customers, "customer_id", "left").groupBy("city").agg(F.sum("amount")).show()
```

## 16 Testing and Code Quality
```python
# test_solutions.py   (run with: pytest test_solutions.py)
import json
from datetime import date, datetime
from unittest.mock import Mock, patch
import sqlite3
import pytest
import requests

def parse_date(raw, formats=("%Y-%m-%d", "%d/%m/%Y")):
    for fmt in formats:
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"bad date {raw!r}")

# 1. Parametrized tests, including the invalid cases
@pytest.mark.parametrize("raw, expected", [
    ("2026-03-01", date(2026, 3, 1)),
    ("25/03/2026", date(2026, 3, 25)),
])
def test_parse_date_valid(raw, expected):
    assert parse_date(raw) == expected

@pytest.mark.parametrize("raw", ["2026-02-30", ""])
def test_parse_date_invalid(raw):
    with pytest.raises(ValueError):
        parse_date(raw)

# 2. A fixture creating a temporary JSONL file with one bad line
def read_jsonl(path, stats):
    stats["bad"] = 0
    for line in open(path, encoding="utf-8"):
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            stats["bad"] += 1

@pytest.fixture
def jsonl_file(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text('{"a": 1}\n{broken\n{"a": 2}\n', encoding="utf-8")
    return p

def test_read_jsonl_skips_bad_lines(jsonl_file):
    stats = {}
    assert [r["a"] for r in read_jsonl(jsonl_file, stats)] == [1, 2]
    assert stats["bad"] == 1

# 3. Mocking requests.get
def count_items(url):
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return len(r.json()["items"])

def test_count_items():
    fake = Mock()
    fake.json.return_value = {"items": [1, 2, 3]}
    with patch("requests.get", return_value=fake) as g:
        assert count_items("https://x/api") == 3
        g.assert_called_once_with("https://x/api", timeout=30)

# 4. Proving an upsert is idempotent with in-memory SQLite
def upsert(conn, rows):
    with conn:
        conn.executemany("INSERT INTO o VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET amt = excluded.amt", rows)

def test_upsert_idempotent():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE o (id INTEGER PRIMARY KEY, amt INTEGER)")
    rows = [(1, 100), (2, 200)]
    upsert(conn, rows)
    upsert(conn, rows)
    assert conn.execute("SELECT COUNT(*), SUM(amt) FROM o").fetchone() == (2, 300)

# 5. cd project && python3 -m pytest -v   → 25 passed
```

## 17 Performance and Concurrency
```python
>>> import timeit, json
>>> items = list(range(100_000))
>>> as_set = set(items)
>>> timeit.timeit(lambda: 99_999 in items, number=200) > timeit.timeit(lambda: 99_999 in as_set, number=200) * 50
True
>>> customers = [{"id": i} for i in range(1, 6)]
>>> orders = [{"order_id": 1, "customer_id": 1}, {"order_id": 2, "customer_id": 9}, {"order_id": 3, "customer_id": 5}]
>>> known = {c["id"] for c in customers}                     # O(m) once
>>> [o["order_id"] for o in orders if o["customer_id"] in known]   # O(n) with O(1) lookups
[1, 3]
>>> from concurrent.futures import ThreadPoolExecutor
>>> from pathlib import Path
>>> def read_page(path):
...     return json.loads(Path(path).read_text(encoding="utf-8"))["data"]
...
>>> paths = sorted(str(p) for p in Path("practice-data").glob("api_orders_page*.json"))
>>> with ThreadPoolExecutor(max_workers=3) as pool:
...     pages = list(pool.map(read_page, paths))              # map keeps the input order
...
>>> [o["order_id"] for page in pages for o in page]
[1, 2, 3, 4, 5, 6, 7, 8]
```
**4.** (a) Compressing 50 large files is **CPU-bound**: threads won't help because of the GIL, so use `ProcessPoolExecutor`. (b) Calling 50 slow APIs is **I/O-bound**: threads (or asyncio) help a lot, because the waiting overlaps.

**5.** `python -m cProfile -s cumulative my_pipeline.py`. For the generator pipeline in file 10, most of the time is in `csv` parsing (`DictReader.__next__`) and file reading. The cleaning steps are cheap.

---

# Exercise solutions

## Easy
```python
>>> # E1
>>> " ".join(w[::-1] for w in "data is fun".split())
'atad si nuf'
>>> # E2
>>> from collections import Counter
>>> sorted(Counter("data eng".replace(" ", "")).items(), key=lambda kv: (-kv[1], kv[0]))
[('a', 2), ('d', 1), ('e', 1), ('g', 1), ('n', 1), ('t', 1)]
>>> # E3
>>> orders = [{"status": " delivered"}, {"status": "DELIVERED"}, {"status": "Shipped"}]
>>> dict(Counter(o["status"].strip().upper() for o in orders))
{'DELIVERED': 2, 'SHIPPED': 1}
>>> # E4
>>> list(dict.fromkeys([3, 1, 3, 2, 1]))
[3, 1, 2]
>>> # E5
>>> def merge_sum(a, b):
...     out = dict(a)
...     for k, v in b.items():
...         out[k] = out.get(k, 0) + v
...     return out
...
>>> merge_sum({"a": 1, "b": 2}, {"b": 3, "c": 4})
{'a': 1, 'b': 5, 'c': 4}
>>> # E6
>>> def missing_numbers(nums, n):
...     return sorted(set(range(1, n + 1)) - set(nums))
...
>>> missing_numbers([1, 2, 4, 7], 7)
[3, 5, 6]
>>> # E7
>>> rows = [{"id": 1, "amt": 5}, {"id": 2, "amt": 6}, {"id": 3}, {"amt": 1, "id": 4}]
>>> expected = set(rows[0])
>>> [i for i, r in enumerate(rows) if set(r) != expected]     # key order doesn't matter: compare sets
[2]
>>> # E8
>>> from collections import defaultdict
>>> groups = defaultdict(list)
>>> for name, dept in [("Ravi", 1), ("Asha", 1), ("Priya", 2)]:
...     groups[dept].append(name)
...
>>> {d: sorted(n) for d, n in groups.items()}
{1: ['Asha', 'Ravi'], 2: ['Priya']}
>>> # E9: O(n log k) instead of sorting everything
>>> import heapq
>>> amounts = [(1, 60800), (2, 800), (3, 12000), (4, 7000), (5, 19000), (6, 60800), (7, 7000), (8, 12800)]
>>> heapq.nlargest(3, amounts, key=lambda t: t[1])
[(1, 60800), (6, 60800), (5, 19000)]
>>> # E10
>>> def hms(seconds):
...     h, rem = divmod(seconds, 3600)
...     m, s = divmod(rem, 60)
...     return f"{h:02d}:{m:02d}:{s:02d}"
...
>>> hms(3725), hms(59), hms(86399)
('01:02:05', '00:00:59', '23:59:59')
```

## Medium
```python
>>> # M1
>>> from collections import Counter
>>> levels, warnings = Counter(), []
>>> for line in open("practice-data/app.log", encoding="utf-8"):
...     _, _, level, *msg = line.split()
...     levels[level] += 1
...     if level == "WARNING":
...         warnings.append(" ".join(msg))
...
>>> dict(levels), warnings
({'INFO': 4, 'WARNING': 2, 'ERROR': 1}, ['bad amount order_id=11 value=12a', 'bad date order_id=10 value=25/03/2026'])
>>> # M2
>>> def flatten(obj, prefix="", sep="_"):
...     out = {}
...     items = obj.items() if isinstance(obj, dict) else enumerate(obj)
...     for k, v in items:
...         key = f"{prefix}{sep}{k}" if prefix else str(k)
...         if isinstance(v, (dict, list)) and v:
...             out.update(flatten(v, key, sep))
...         else:
...             out[key] = v
...     return out
...
>>> flatten({"a": {"b": 1}, "tags": ["x", "y"], "empty": []})
{'a_b': 1, 'tags_0': 'x', 'tags_1': 'y', 'empty': []}
>>> # M3
>>> import json
>>> from datetime import datetime, timedelta
>>> from collections import defaultdict
>>> times = defaultdict(list)
>>> for line in open("practice-data/events.jsonl", encoding="utf-8"):
...     try:
...         e = json.loads(line)
...     except json.JSONDecodeError:
...         continue
...     times[e["user_id"]].append(datetime.fromisoformat(e["ts"].replace("Z", "+00:00")))
...
>>> def count_sessions(ts_list, gap=timedelta(minutes=30)):
...     ts_list = sorted(ts_list)
...     return 1 + sum(1 for a, b in zip(ts_list, ts_list[1:]) if b - a > gap)
...
>>> {u: count_sessions(ts) for u, ts in sorted(times.items())}
{1: 2, 2: 2}
>>> # M4
>>> def first_unique(s):
...     counts = Counter(s)
...     return next((ch for ch in s if counts[ch] == 1), None)
...
>>> first_unique("swiss"), first_unique("aabb")
('w', None)
>>> # M5: O(n) with a dict of value → index
>>> def two_sum(nums, target):
...     seen = {}
...     for i, n in enumerate(nums):
...         if target - n in seen:
...             return seen[target - n], i
...         seen[n] = i
...     return None
...
>>> two_sum([60800, 800, 12000, 7000], 19000)
(2, 3)
>>> # M6
>>> def merge_intervals(intervals):
...     merged = []
...     for start, end in sorted(intervals):
...         if merged and start <= merged[-1][1]:
...             merged[-1] = (merged[-1][0], max(merged[-1][1], end))
...         else:
...             merged.append((start, end))
...     return merged
...
>>> merge_intervals([(1, 3), (2, 6), (8, 10), (9, 12)])
[(1, 6), (8, 12)]
>>> # M7
>>> from pathlib import Path
>>> def write_parts(records, folder, max_records):
...     folder = Path(folder)
...     folder.mkdir(parents=True, exist_ok=True)
...     paths, part, f, n = [], 0, None, 0
...     for rec in records:
...         if f is None or n == max_records:
...             if f:
...                 f.close()
...             path = folder / f"part-{part:04d}.jsonl"
...             f, n, part = open(path, "w", encoding="utf-8"), 0, part + 1
...             paths.append(path.name)
...         f.write(json.dumps(rec) + "\n")
...         n += 1
...     if f:
...         f.close()
...     return paths
...
>>> recs = [{"id": i} for i in range(8)]
>>> write_parts(recs, "output/parts", 3)
['part-0000.jsonl', 'part-0001.jsonl', 'part-0002.jsonl']
>>> # M8
>>> def compare_schemas(old, new):
...     return {"added": sorted(new.keys() - old.keys()),
...             "removed": sorted(old.keys() - new.keys()),
...             "changed": {c: (old[c], new[c]) for c in old.keys() & new.keys() if old[c] != new[c]}}
...
>>> compare_schemas({"order_id": "int", "amount": "int", "status": "string"},
...                 {"order_id": "int", "amount": "decimal", "status": "string", "channel": "string"})
{'added': ['channel'], 'removed': [], 'changed': {'amount': ('int', 'decimal')}}
>>> # M9
>>> from datetime import date
>>> def fill_and_roll(pairs, window=3):
...     values = {date.fromisoformat(d): v for d, v in pairs}
...     start, end = min(values), max(values)
...     series = [(start + timedelta(days=n), values.get(start + timedelta(days=n), 0))
...               for n in range((end - start).days + 1)]
...     out = []
...     for i, (d, v) in enumerate(series):
...         win = [x for _, x in series[max(0, i - window + 1): i + 1]]
...         out.append((d.isoformat(), v, round(sum(win) / len(win), 2)))
...     return out
...
>>> fill_and_roll([("2026-03-01", 10), ("2026-03-02", 20), ("2026-03-04", 40)])
[('2026-03-01', 10, 10.0), ('2026-03-02', 20, 15.0), ('2026-03-03', 0, 10.0), ('2026-03-04', 40, 20.0)]
>>> # M10: a hash join
>>> def left_join(orders, customers):
...     by_id = {c["customer_id"]: c for c in customers}
...     return [{**o, "name": by_id.get(o["customer_id"], {}).get("name", "UNKNOWN")} for o in orders]
...
>>> left_join([{"order_id": 1, "customer_id": 1}, {"order_id": 11, "customer_id": 9}],
...           [{"customer_id": 1, "name": "Anil"}])
[{'order_id': 1, 'customer_id': 1, 'name': 'Anil'}, {'order_id': 11, 'customer_id': 9, 'name': 'UNKNOWN'}]
>>> # M11
>>> import re
>>> from itertools import groupby
>>> def rle_encode(s):
...     return "".join(f"{ch}{len(list(g))}" for ch, g in groupby(s))
...
>>> def rle_decode(s):
...     return "".join(ch * int(n) for ch, n in re.findall(r"(\D)(\d+)", s))
...
>>> rle_encode("aaabccdddd"), rle_decode("a3b1c2d4")
('a3b1c2d4', 'aaabccdddd')
>>> # M12: a stack
>>> def balanced(s):
...     pairs, stack = {")": "(", "]": "[", "}": "{"}, []
...     for ch in s:
...         if ch in "([{":
...             stack.append(ch)
...         elif ch in pairs:
...             if not stack or stack.pop() != pairs[ch]:
...                 return False
...     return not stack
...
>>> balanced("{[()]}"), balanced("([)]"), balanced("(("), balanced("")
(True, False, False, True)
```

## Hard
```python
>>> # H1: retry decorator with an injectable sleep (so tests don't really wait)
>>> import functools
>>> def retry(exceptions=(Exception,), attempts=3, base_delay=0.5, sleep=None):
...     import time
...     sleep = sleep or time.sleep
...     def decorator(func):
...         @functools.wraps(func)
...         def wrapper(*args, **kwargs):
...             for attempt in range(1, attempts + 1):
...                 try:
...                     return func(*args, **kwargs)
...                 except exceptions:
...                     if attempt == attempts:
...                         raise
...                     sleep(base_delay * 2 ** (attempt - 1))
...         return wrapper
...     return decorator
...
>>> delays = []
>>> outcomes = iter([TimeoutError(), TimeoutError(), "done"])
>>> @retry(exceptions=(TimeoutError,), attempts=3, base_delay=0.1, sleep=delays.append)
... def call():
...     r = next(outcomes)
...     if isinstance(r, Exception):
...         raise r
...     return r
...
>>> call(), delays
('done', [0.1, 0.2])
>>> @retry(exceptions=(TimeoutError,), sleep=delays.append)
... def bad_input():
...     raise ValueError("bad request")           # NOT retried: not in `exceptions`
...
>>> bad_input()
Traceback (most recent call last):
  ...
ValueError: bad request
>>> # H2: token bucket with an injectable clock
>>> class RateLimiter:
...     def __init__(self, rate_per_sec, capacity, clock):
...         self.rate, self.capacity, self.clock = rate_per_sec, capacity, clock
...         self.tokens = capacity
...         self.last = clock()
...     def allow(self):
...         now = self.clock()
...         self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
...         self.last = now
...         if self.tokens >= 1:
...             self.tokens -= 1
...             return True
...         return False
...
>>> t = [0.0]
>>> rl = RateLimiter(rate_per_sec=2, capacity=2, clock=lambda: t[0])
>>> [rl.allow(), rl.allow(), rl.allow()]           # the burst of 2 is used up
[True, True, False]
>>> t[0] = 0.5                                     # half a second later → 1 new token
>>> [rl.allow(), rl.allow()]
[True, False]
>>> # H3: top-K words, streaming (memory ≈ the number of DISTINCT words, not the file size)
>>> import heapq, re
>>> from collections import Counter
>>> def top_k_words(path, k):
...     counts = Counter()
...     with open(path, encoding="utf-8") as f:
...         for line in f:
...             counts.update(re.findall(r"[a-z']+", line.lower()))
...     return heapq.nlargest(k, counts.items(), key=lambda kv: (kv[1], kv[0]))
...
>>> _ = open("output/words.txt", "w").write("the data and the lake\nthe lake house\ndata data\n")
>>> top_k_words("output/words.txt", 2)
[('the', 3), ('data', 3)]
>>> # H4: SCD Type 2 in pure Python
>>> def scd2_merge(dim, changes):
...     out = [dict(r) for r in dim]
...     current = {r["id"]: r for r in out if r["is_current"]}
...     for ch in sorted(changes, key=lambda c: c["change_date"]):
...         cur = current.get(ch["id"])
...         if cur and cur["city"] == ch["city"]:
...             continue                                   # no real change
...         if cur:
...             cur["valid_to"], cur["is_current"] = ch["change_date"], False    # close the old version
...         new = {"id": ch["id"], "city": ch["city"], "valid_from": ch["change_date"],
...                "valid_to": None, "is_current": True}
...         out.append(new)
...         current[ch["id"]] = new
...     return sorted(out, key=lambda r: (r["id"], r["valid_from"]))
...
>>> dim = [{"id": 1, "city": "Bangalore", "valid_from": "2025-11-01", "valid_to": None, "is_current": True},
...        {"id": 2, "city": "Mumbai", "valid_from": "2025-12-15", "valid_to": None, "is_current": True}]
>>> changes = [{"id": 1, "city": "Mysore", "change_date": "2026-02-10"},
...            {"id": 2, "city": "Mumbai", "change_date": "2026-02-11"},
...            {"id": 3, "city": "Chennai", "change_date": "2026-01-07"}]
>>> for r in scd2_merge(dim, changes):
...     print(r)
...
{'id': 1, 'city': 'Bangalore', 'valid_from': '2025-11-01', 'valid_to': '2026-02-10', 'is_current': False}
{'id': 1, 'city': 'Mysore', 'valid_from': '2026-02-10', 'valid_to': None, 'is_current': True}
{'id': 2, 'city': 'Mumbai', 'valid_from': '2025-12-15', 'valid_to': None, 'is_current': True}
{'id': 3, 'city': 'Chennai', 'valid_from': '2026-01-07', 'valid_to': None, 'is_current': True}
>>> # H5: schema drift detector
>>> import csv
>>> from pathlib import Path
>>> folder = Path("output/drift")
>>> folder.mkdir(parents=True, exist_ok=True)
>>> for name, header in [("a.csv", "order_id,amount,status"), ("b.csv", "order_id,amount,status,channel"),
...                      ("c.csv", "order_id,status")]:
...     _ = (folder / name).write_text(header + "\n", encoding="utf-8")
...
>>> def detect_drift(folder, reference):
...     report = {}
...     for p in sorted(Path(folder).glob("*.csv")):
...         with open(p, newline="", encoding="utf-8") as f:
...             header = next(csv.reader(f), [])
...         extra, missing = sorted(set(header) - set(reference)), sorted(set(reference) - set(header))
...         if extra or missing:
...             report[p.name] = {"extra": extra, "missing": missing}
...     return report
...
>>> detect_drift(folder, ["order_id", "amount", "status"])
{'b.csv': {'extra': ['channel'], 'missing': []}, 'c.csv': {'extra': [], 'missing': ['amount']}}
>>> # H6: topological sort (Kahn's algorithm), the way Airflow orders tasks
>>> def task_order(deps):
...     indegree = {t: len(d) for t, d in deps.items()}
...     children = {t: [] for t in deps}
...     for t, ds in deps.items():
...         for d in ds:
...             children[d].append(t)
...     ready = sorted(t for t, n in indegree.items() if n == 0)
...     order = []
...     while ready:
...         t = ready.pop(0)
...         order.append(t)
...         for c in children[t]:
...             indegree[c] -= 1
...             if indegree[c] == 0:
...                 ready.append(c)
...         ready.sort()
...     if len(order) != len(deps):
...         raise ValueError(f"cycle detected among: {sorted(set(deps) - set(order))}")
...     return order
...
>>> task_order({"extract": [], "clean": ["extract"], "load": ["clean"], "dq": ["load"], "notify": ["dq", "load"]})
['extract', 'clean', 'load', 'dq', 'notify']
>>> task_order({"a": ["b"], "b": ["a"], "c": []})
Traceback (most recent call last):
  ...
ValueError: cycle detected among: ['a', 'b']
>>> # H7: streaming dedupe within a window of the last N distinct ids
>>> from collections import deque
>>> def dedupe_window(events, n):
...     window, seen = deque(), set()
...     for e in events:
...         if e in seen:
...             continue
...         yield e
...         window.append(e)
...         seen.add(e)
...         if len(window) > n:
...             seen.discard(window.popleft())     # forget the oldest: memory stays bounded at n
...
>>> list(dedupe_window([1, 2, 1, 3, 4, 1, 5, 2], n=3))
[1, 2, 3, 4, 1, 5, 2]
>>> # H8: partition a CSV by a column, streaming
>>> def partition_csv(path, column, out_dir):
...     out_dir = Path(out_dir)
...     out_dir.mkdir(parents=True, exist_ok=True)
...     writers, files, counts = {}, [], {}
...     with open(path, newline="", encoding="utf-8") as f:
...         reader = csv.DictReader(f)
...         for row in reader:
...             key = row[column].strip().upper()
...             if key not in writers:
...                 fh = open(out_dir / f"{column}={key}.csv", "w", newline="", encoding="utf-8")
...                 files.append(fh)
...                 writers[key] = csv.DictWriter(fh, fieldnames=reader.fieldnames)
...                 writers[key].writeheader()
...             writers[key].writerow(row)
...             counts[key] = counts.get(key, 0) + 1
...     for fh in files:
...         fh.close()
...     return dict(sorted(counts.items()))
...
>>> partition_csv("practice-data/orders.csv", "status", "output/partitions")
{'CANCELLED': 1, 'DELIVERED': 9, 'PENDING': 1, 'SHIPPED': 1}
```

---

## Predict the Output Answers
| # | Output | Why |
|---|---|---|
| 1 | `[1, 2, 3, 4]` | `b` is the same list as `a`; `+=` on a list modifies it in place |
| 2 | `[1, 2] [1, 2]` | The mutable default list is shared between calls, and both results refer to the same list |
| 3 | `[1, 2, 2, 4]` | Nested loops: (1·1, 1·2, 2·1, 2·2) |
| 4 | `{True: 'c'}` | `True == 1 == 1.0` with the same hash → one key; the first key object is kept, the last value wins |
| 5 | `(1, [2, 3, 4])` | The tuple is immutable, but the list inside it isn't |
| 6 | `['A', 'B', 'b', 'c'] ['A', 'b', 'B', 'c']` | Uppercase sorts before lowercase; `key=str.lower` ignores case (and the sort is stable) |
| 7 | `False 2 4` | Float error; `round()` uses banker's rounding (to the nearest even number) |
| 8 | `5 0` | A generator can only be consumed once |

---

**Next:** [21: Python Interview Questions (with answers)](21-interview-questions.md)
