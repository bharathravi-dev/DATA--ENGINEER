# 10: Iterators, Generators, Decorators & Context Managers

> Four "advanced" features that make data engineering code **memory-efficient** (generators), **clean** (decorators) and **safe** (context managers). They also come up often in interviews.

## What you'll learn
- Iterables vs iterators, and the iterator protocol
- Generators with `yield`: lazy, streaming data processing
- Building generator pipelines (extract → filter → transform), and `itertools`
- Decorators: functions that wrap functions (timing, logging, retry)
- Context managers: `with`, writing your own with a class or `@contextmanager`

---

## 1. Iterables vs iterators

- An **iterable** is anything you can loop over: list, str, dict, file, range.
- An **iterator** is an object that produces the **next** value on demand, and remembers where it is.
```python
>>> nums = [10, 20, 30]          # iterable
>>> it = iter(nums)              # get an iterator
>>> next(it), next(it), next(it)
(10, 20, 30)
>>> next(it)
Traceback (most recent call last):
  ...
StopIteration
```
A `for` loop does exactly this: it calls `iter()`, then `next()` until `StopIteration`.
**Iterators are single-use:**
```python
>>> squares = map(lambda x: x * x, [1, 2, 3])     # map returns an iterator
>>> list(squares)
[1, 4, 9]
>>> list(squares)                                 # already used up!
[]
```

---

## 2. ⭐ Generators: lazy sequences with yield

A **generator function** uses `yield` instead of `return`. Each `yield` hands back one value and **pauses** the function; the next `next()` resumes it where it left off.
```python
>>> def count_up_to(n):
...     i = 1
...     while i <= n:
...         yield i              # produce a value and pause here
...         i += 1
...
>>> gen = count_up_to(3)
>>> gen
<generator object count_up_to at 0x...>
>>> next(gen), next(gen), next(gen)
(1, 2, 3)
>>> list(count_up_to(5))
[1, 2, 3, 4, 5]
```

### Why generators matter: memory
```
List approach:      read ALL 50M rows into memory → filter → transform → write    💥 out of memory
Generator approach: read 1 row → filter → transform → write → next row…          ✅ constant memory
```
```python
>>> import sys
>>> big_list = [x * 2 for x in range(1_000_000)]
>>> big_gen = (x * 2 for x in range(1_000_000))
>>> sys.getsizeof(big_list) > 8_000_000, sys.getsizeof(big_gen) < 500
(True, True)
```

### ⭐ A generator pipeline: streaming ETL in pure Python
Each stage takes an iterator and yields results, so rows flow through one at a time:
```python
>>> import csv, json
>>> def read_csv(path):
...     with open(path, newline="", encoding="utf-8") as f:
...         yield from csv.DictReader(f)                  # yield every row from another iterable
...
>>> def only_valid(rows):
...     for r in rows:
...         if r["amount"].strip().isdigit():
...             yield r
...
>>> def to_typed(rows):
...     for r in rows:
...         yield {"order_id": int(r["order_id"]), "amount": int(r["amount"]),
...                "status": r["status"].strip().upper()}
...
>>> def dedupe(rows, key="order_id"):
...     seen = set()
...     for r in rows:
...         if r[key] not in seen:
...             seen.add(r[key])
...             yield r
...
>>> pipeline = dedupe(to_typed(only_valid(read_csv("practice-data/orders.csv"))))
>>> rows = list(pipeline)                 # nothing actually runs until we consume the pipeline
>>> len(rows), sum(r["amount"] for r in rows)
(9, 181700)
```
This is the same **lazy evaluation** idea as Spark: transformations build a plan, and an action (`collect`, `write`) triggers the work.

### Infinite and paginated generators
```python
>>> def fetch_pages(total_pages):
...     """Simulates an API: yields one page of records at a time."""
...     page = 1
...     while page <= total_pages:
...         with open(f"practice-data/api_orders_page{page}.json", encoding="utf-8") as f:
...             body = json.load(f)
...         yield from body["data"]                   # yield the records, not the page
...         if page >= body["total_pages"]:
...             break
...         page += 1
...
>>> [o["order_id"] for o in fetch_pages(10)]
[1, 2, 3, 4, 5, 6, 7, 8]
```
The caller just loops over the records. It doesn't care about pagination. File 13 does this with a real HTTP API.

---

## 3. itertools: the generator toolbox

```python
>>> from itertools import islice, chain, groupby, count, accumulate, product, combinations
>>> list(islice(count(100), 3))                         # the first 3 values of an infinite counter
[100, 101, 102]
>>> list(chain([1, 2], [3], [4, 5]))                     # concatenate iterables lazily
[1, 2, 3, 4, 5]
>>> list(accumulate([60800, 12000, 7000]))               # running total
[60800, 72800, 79800]
>>> list(combinations(["Laptop", "Mouse", "Desk"], 2))   # pairs (market-basket analysis)
[('Laptop', 'Mouse'), ('Laptop', 'Desk'), ('Mouse', 'Desk')]
>>> list(product(["dev", "prod"], ["us", "in"]))         # cartesian product (a cross join)
[('dev', 'us'), ('dev', 'in'), ('prod', 'us'), ('prod', 'in')]
>>> events = [("u1", "view"), ("u1", "cart"), ("u2", "view"), ("u1", "buy")]
>>> [(k, len(list(g))) for k, g in groupby(events, key=lambda e: e[0])]   # ⚠️ groups CONSECUTIVE keys only
[('u1', 2), ('u2', 1), ('u1', 1)]
>>> [(k, len(list(g))) for k, g in groupby(sorted(events), key=lambda e: e[0])]   # sort first
[('u1', 3), ('u2', 1)]
```
`itertools.batched(iterable, n)` (3.12+) splits into chunks, like the `batches()` helper in file 07.

---

## 4. ⭐ Decorators

A **decorator** is a function that takes a function and returns an enhanced version of it. `@decorator` above a `def` is shorthand for `func = decorator(func)`.

**Analogy:** gift wrapping. The gift (your function) stays the same; the wrapper adds something around it (timing, logging, retrying).

### Step by step
```python
>>> def shout(func):
...     def wrapper(*args, **kwargs):         # accept any arguments
...         result = func(*args, **kwargs)    # call the original
...         return result.upper()             # add behaviour
...     return wrapper
...
>>> @shout
... def greet(name):
...     return f"hello {name}"
...
>>> greet("asha")
'HELLO ASHA'
```

### A timing decorator (with functools.wraps)
```python
>>> import functools, time
>>> def timed(func):
...     @functools.wraps(func)                 # keeps the original name and docstring
...     def wrapper(*args, **kwargs):
...         start = time.perf_counter()
...         try:
...             return func(*args, **kwargs)
...         finally:
...             elapsed = time.perf_counter() - start
...             print(f"{func.__name__} took {elapsed:.2f}s")
...     return wrapper
...
>>> @timed
... def transform(rows):
...     return [r * 2 for r in rows]
...
>>> transform([1, 2, 3])
transform took 0.00s
[2, 4, 6]
>>> transform.__name__                         # without wraps this would say "wrapper"
'transform'
```

### A decorator with arguments: @retry(...)
That's three levels of functions: the outer one takes the arguments, the middle one takes the function, and the inner one does the work.
```python
>>> def retry(times=3, exceptions=(Exception,), delay=0.0):
...     def decorator(func):
...         @functools.wraps(func)
...         def wrapper(*args, **kwargs):
...             for attempt in range(1, times + 1):
...                 try:
...                     return func(*args, **kwargs)
...                 except exceptions as e:
...                     if attempt == times:
...                         raise
...                     print(f"{func.__name__}: attempt {attempt} failed: {e}")
...                     time.sleep(delay * 2 ** (attempt - 1))
...         return wrapper
...     return decorator
...
>>> state = {"calls": 0}
>>> @retry(times=3, exceptions=(ConnectionError,))
... def get_data():
...     state["calls"] += 1
...     if state["calls"] < 3:
...         raise ConnectionError("network blip")
...     return "data"
...
>>> get_data()
get_data: attempt 1 failed: network blip
get_data: attempt 2 failed: network blip
'data'
```
**Where you'll see decorators:** Airflow's `@dag` / `@task`, pytest's `@pytest.fixture` / `@pytest.mark.parametrize`, Spark's `@F.udf` / `@pandas_udf`, `@dataclass`, `@property`, `@lru_cache`, Flask/FastAPI's `@app.get`.

---

## 5. Context managers: `with`

A **context manager** sets something up, gives it to you, and **always cleans up**, even on errors. Files are the classic example; database connections, locks, temp directories and timers are others.

### With a class: `__enter__` / `__exit__`
```python
>>> class Timer:
...     def __init__(self, label):
...         self.label = label
...     def __enter__(self):                          # runs at the start of `with`
...         self.start = time.perf_counter()
...         return self                               # bound to the `as` variable
...     def __exit__(self, exc_type, exc, tb):        # runs at the end, even on error
...         self.elapsed = time.perf_counter() - self.start
...         status = "failed" if exc_type else "ok"
...         print(f"[{self.label}] {status}")
...         return False                              # False → don't swallow the exception
...
>>> with Timer("load") as t:
...     total = sum(range(1000))
...
[load] ok
>>> with Timer("bad step"):
...     1 / 0
...
Traceback (most recent call last):
  ...
ZeroDivisionError: division by zero
```
(The "[bad step] failed" line is printed before the traceback in a real run. The doctest output above shows only the exception.)

### With @contextmanager (simpler)
```python
>>> from contextlib import contextmanager
>>> import sqlite3
>>> @contextmanager
... def transaction(db_path):
...     conn = sqlite3.connect(db_path)
...     try:
...         yield conn                 # everything before yield = setup; after = teardown
...         conn.commit()              # success → commit
...     except Exception:
...         conn.rollback()            # failure → roll back
...         raise
...     finally:
...         conn.close()
...
>>> with transaction(":memory:") as conn:
...     conn.execute("CREATE TABLE t (x INT)")
...     conn.execute("INSERT INTO t VALUES (1)")
...     conn.execute("SELECT COUNT(*) FROM t").fetchone()
...
<sqlite3.Cursor object at 0x...>
<sqlite3.Cursor object at 0x...>
(1,)
```
Other handy ones: `tempfile.TemporaryDirectory()`, `contextlib.suppress(FileNotFoundError)`, `threading.Lock()`, and several resources in one statement: `with open(a) as src, open(b, "w") as dst:`.

---

## In PySpark
- Spark DataFrames are **lazy, like generators**: transformations build a plan, actions execute it. If you understand generator pipelines, you understand the Spark execution model.
- `df.toLocalIterator()` streams rows to the driver partition by partition (unlike `collect()`, which loads everything).
- `mapPartitions(func)`: `func` receives an **iterator** of rows and should `yield` results. That's the generator pattern, used for per-partition setup such as opening one DB connection per partition.
- Decorators: `@F.udf(returnType=...)`, `@pandas_udf`, and Databricks' `@dlt.table`.

## Common mistakes
1. Reusing an exhausted iterator or generator
2. `return` with a value inside a generator (it ends the iteration, and the value is ignored by `for`)
3. `itertools.groupby` without sorting first
4. Decorators without `functools.wraps` (breaks the names, docs and debugging)
5. A decorator wrapper that forgets to `return` the result
6. `__exit__` returning True by accident (it swallows exceptions)

## Interview questions
1. Iterable vs iterator vs generator?
2. `yield` vs `return`?
3. Why are generators memory-efficient? Give a data engineering example.
4. What is a decorator? Write a timing decorator.
5. How do you write a decorator that takes arguments?
6. What is a context manager? How do you write one?
7. What does `yield from` do?
8. List comprehension vs generator expression vs generator function?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#10-generators-decorators-context-managers))
1. Write a generator `read_jsonl(path)` that yields parsed records and skips (and counts) bad lines.
2. Write `chunked(iterable, size)` as a generator, and test it on `range(10)` with size 4.
3. Write a `@log_calls` decorator that prints the function name, its arguments and its return value.
4. Write a context manager `change_dir(path)` that temporarily changes the working directory and always changes back.
5. Use a generator pipeline to compute total revenue per status from `orders.csv`, without ever building a full list.

**Next:** [11-modules-packages-config-cli.md](11-modules-packages-config-cli.md)
