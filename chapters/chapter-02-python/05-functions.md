# 05: Functions ⭐

## What you'll learn
- Defining and calling functions; `return` vs `print`
- Positional, keyword, default, keyword-only and positional-only arguments
- `*args` and `**kwargs`, and unpacking when calling
- ⚠️ The mutable default argument trap
- Scope (LEGB), `global` / `nonlocal`, closures
- `lambda`, `map`, `filter`, `sorted(key=…)`, `functools` (`reduce`, `partial`, `lru_cache`)
- Type hints and docstrings: writing functions others can use
- Pure functions and why pipelines should be built from small, testable functions

---

## 1. Why functions?

A **function** is a named, reusable block of logic: **input → processing → output**.
```python
>>> def clean_status(status):
...     """Normalize a raw status value: trim spaces and uppercase."""
...     return status.strip().upper()
...
>>> clean_status("  delivered ")
'DELIVERED'
>>> clean_status("Shipped")
'SHIPPED'
```
**Benefits:** reuse (one fix updates every caller), testability (file 16), readability (`clean_status(x)` explains itself), and composing pipelines from small steps.

### return vs print
```python
>>> def add_tax_print(amount):
...     print(amount * 1.18)
...
>>> def add_tax(amount):
...     return amount * 1.18
...
>>> x = add_tax_print(100)     # prints, but returns None
118.0
>>> x is None
True
>>> y = add_tax(100)           # returns a value you can use
>>> round(y + 10, 2)
128.0
```
**Rule:** functions should `return` results. Printing is for the very top level (or use logging, file 08).

Returning several values returns a tuple:
```python
>>> def min_max(values):
...     return min(values), max(values)
...
>>> lo, hi = min_max([12000, 800, 60800])
>>> lo, hi
(800, 60800)
```

---

## 2. Arguments

```python
>>> def make_order(order_id, amount, status="PENDING", currency="INR"):
...     return {"order_id": order_id, "amount": amount, "status": status, "currency": currency}
...
>>> make_order(1, 60800)                              # positional + defaults
{'order_id': 1, 'amount': 60800, 'status': 'PENDING', 'currency': 'INR'}
>>> make_order(2, 800, currency="USD")                # keyword argument: skip status
{'order_id': 2, 'amount': 800, 'status': 'PENDING', 'currency': 'USD'}
>>> make_order(amount=7000, order_id=7, status="SHIPPED")   # all keyword: any order
{'order_id': 7, 'amount': 7000, 'status': 'SHIPPED', 'currency': 'INR'}
```
Rules: positional arguments come before keyword arguments, and parameters with defaults come after those without.

### Keyword-only and positional-only arguments
```python
>>> def load(path, *, overwrite=False, batch_size=1000):   # everything after * must be passed by keyword
...     return path, overwrite, batch_size
...
>>> load("orders.csv", overwrite=True)
('orders.csv', True, 1000)
>>> load("orders.csv", True)
Traceback (most recent call last):
  ...
TypeError: load() takes 1 positional argument but 2 were given
```
Keyword-only flags make calls self-documenting: `load(p, overwrite=True)` is far clearer than `load(p, True)`.
(`def f(a, b, /, c)`: parameters before `/` are positional-only. You'll see this in library signatures.)

### *args and **kwargs
```python
>>> def total(*amounts):                     # *args: any number of positional args → a tuple
...     return sum(amounts)
...
>>> total(60800, 800, 12000)
73600
>>> def build_record(**fields):              # **kwargs: any number of keyword args → a dict
...     return {k: v for k, v in fields.items() if v is not None}
...
>>> build_record(id=1, name="Anil", email=None)
{'id': 1, 'name': 'Anil'}
>>> def log_event(event, *args, **kwargs):
...     return event, args, kwargs
...
>>> log_event("load", "orders", rows=8, seconds=1.2)
('load', ('orders',), {'rows': 8, 'seconds': 1.2})
```
### Unpacking when calling
```python
>>> values = [1, 60800]
>>> options = {"status": "DELIVERED", "currency": "INR"}
>>> make_order(*values, **options)
{'order_id': 1, 'amount': 60800, 'status': 'DELIVERED', 'currency': 'INR'}
```
You'll see `**kwargs` everywhere in data engineering libraries: `spark.read.options(**opts)`, `requests.get(url, **request_kwargs)`, Airflow operators, and so on.

---

## 3. ⚠️ The mutable default argument trap (a classic interview question)

```python
>>> def add_tag(tag, tags=[]):               # ❌ the default list is created ONCE, at definition time
...     tags.append(tag)
...     return tags
...
>>> add_tag("premium")
['premium']
>>> add_tag("vip")                           # surprise: it remembers the previous call!
['premium', 'vip']
```
✅ Fix: use `None` as the default and create the list inside:
```python
>>> def add_tag(tag, tags=None):
...     if tags is None:
...         tags = []
...     tags.append(tag)
...     return tags
...
>>> add_tag("premium"), add_tag("vip")
(['premium'], ['vip'])
```
The same applies to `{}` and any other mutable default.

---

## 4. Scope: where a variable is visible (LEGB)

Python looks names up in this order: **L**ocal → **E**nclosing function → **G**lobal (module) → **B**uilt-in.
```python
>>> rate = 0.18                       # global
>>> def price_with_tax(amount):
...     tax = amount * rate           # rate is read from global scope; tax is local
...     return amount + tax
...
>>> price_with_tax(100)
118.0
```
Assigning to a name inside a function makes it **local**, unless you declare it `global` (avoid that) or `nonlocal` (for an enclosing function):
```python
>>> counter = 0
>>> def bump():
...     counter += 1                  # ❌ UnboundLocalError: counter is treated as local
...
>>> bump()
Traceback (most recent call last):
  ...
UnboundLocalError: cannot access local variable 'counter' where it is not associated with a value
```
**Best practice:** pass values in as arguments and return results out. Avoid global state. It makes code testable and safe to run in parallel (Spark executors don't share your globals!).

### Closures: functions that remember values
```python
>>> def make_threshold_filter(min_amount):
...     def keep(order):
...         return order["amount"] >= min_amount     # remembers min_amount
...     return keep
...
>>> big = make_threshold_filter(50000)
>>> big({"amount": 60800}), big({"amount": 800})
(True, False)
```

---

## 5. lambda, map, filter, sorted

A **lambda** is a small anonymous one-expression function, mostly used as a `key=` or a callback:
```python
>>> square = lambda x: x * x          # (normally you'd just use def)
>>> square(4)
16
>>> emps = [("Asha", 150000), ("Priya", 110000), ("Ravi", 120000)]
>>> sorted(emps, key=lambda e: e[1])
[('Priya', 110000), ('Ravi', 120000), ('Asha', 150000)]
>>> max(emps, key=lambda e: e[1])[0]
'Asha'
```
`map` and `filter` apply functions lazily (wrap them in `list()` to see the results):
```python
>>> list(map(str.upper, ["delivered", "shipped"]))
['DELIVERED', 'SHIPPED']
>>> list(filter(lambda a: a > 10000, [60800, 800, 12000]))
[60800, 12000]
```
> In modern Python, **comprehensions are usually preferred** over `map`/`filter` with lambdas: `[a for a in amounts if a > 10000]`.
> But in **PySpark RDDs** you'll write exactly this style: `rdd.map(lambda x: (x[0], x[1])).filter(lambda kv: kv[1] > 0)` (course Phase 2: Spark Core).

### functools
```python
>>> from functools import reduce, partial, lru_cache
>>> reduce(lambda acc, x: acc + x, [1, 2, 3, 4], 0)       # fold a list into one value
10
>>> def convert(amount, rate):
...     return round(amount * rate, 2)
...
>>> inr_to_usd = partial(convert, rate=0.012)              # pre-fill an argument
>>> inr_to_usd(60800)
729.6
>>> @lru_cache(maxsize=None)                               # memoize: cache results of pure functions
... def fib(n):
...     return n if n < 2 else fib(n - 1) + fib(n - 2)
...
>>> fib(50)
12586269025
```
`reduce` is the idea behind Spark's `reduceByKey` and `reduce`. `lru_cache` is handy for repeated lookups (e.g. the same API metadata call).

---

## 6. Type hints & docstrings: professional functions

```python
from typing import Optional

def parse_amount(raw: str, *, default: Optional[int] = None) -> Optional[int]:
    """Convert a raw amount string to an int.

    Args:
        raw: The value as read from the source file, e.g. " 60800 ".
        default: Value to return when `raw` is empty or invalid.

    Returns:
        The parsed integer, or `default` if parsing fails.

    Examples:
        >>> parse_amount(" 60800 ")
        60800
        >>> parse_amount("12a") is None
        True
    """
    raw = raw.strip()
    return int(raw) if raw.isdigit() else default
```
- **Type hints** (`raw: str`, `-> Optional[int]`) **aren't enforced at runtime**. They document intent and let editors and tools like `mypy` catch bugs before you run anything.
- Modern syntax (3.10+): `int | None` instead of `Optional[int]`; `list[str]`, `dict[str, int]` instead of `List`, `Dict`.
- A **docstring** (the triple-quoted string) documents what the function does. It shows up in `help(parse_amount)` and in IDE tooltips. The `>>>` examples inside can even be run as tests with `doctest`.

Common hint types:
```python
def f(a: int, b: float, c: str, d: bool) -> None: ...
def g(rows: list[dict[str, str]]) -> dict[int, list[str]]: ...
def h(callback: "Callable[[str], int]") -> None: ...       # from typing / collections.abc
```

---

## 7. Designing pipeline functions

**Pure function** = same input → same output, with no side effects (no file writes, no global changes). Pure functions are trivial to test and safe to run in parallel.

```python
# ❌ One giant function: reads, cleans, writes, prints. Hard to test or reuse.
def run():
    ...  # 200 lines

# ✅ Small composable steps
def extract(path: str) -> list[dict]: ...
def clean(rows: list[dict]) -> tuple[list[dict], list[dict]]: ...   # pure: returns (good, rejected)
def load(rows: list[dict], db_path: str) -> int: ...
def run(config: dict) -> None:
    good, rejected = clean(extract(config["input"]))
    load(good, config["db"])
```
This is exactly the structure of the [mini project](18-mini-project-etl.md).

---

## In PySpark
- `def` functions build **transformations**: `def add_flags(df): return df.withColumn(...)`, chained with `df.transform(add_flags)`.
- Lambdas appear in RDD code and `sorted(..., key=...)`.
- A **Python UDF** (`@F.udf`) wraps a Python function to run on each row. It's slow (data is serialized to Python), so prefer built-in `F.` functions. Covered in the course and Chapter 7.
- Closures matter: functions sent to executors capture variables. A big object captured by mistake gets serialized and shipped with every task.

## Common mistakes
1. Mutable default arguments
2. `print` instead of `return`
3. Forgetting `return`, so the function returns None
4. Relying on global variables inside functions
5. Huge functions that do everything
6. Lambdas that are too complex to read (use `def`)
7. Assuming type hints validate data at runtime (they don't; use pydantic or explicit checks)

## Interview questions
1. What are `*args` and `**kwargs`?
2. Explain the mutable default argument problem.
3. What is a lambda? Where would you use one?
4. What is a closure?
5. What's the LEGB rule?
6. `map`/`filter` vs list comprehensions?
7. Are type hints enforced?
8. What is a pure function, and why does it matter in data pipelines?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#05-functions))
1. Write `safe_divide(a, b, default=0.0)` that returns the default on division by zero.
2. Write `summarize(*amounts)` returning a dict with count, total, min, max and avg (avg rounded to 2 decimals). Handle zero arguments.
3. Write `make_validator(required_fields)` that returns a function, which returns the list of missing fields for a record.
4. Sort `[("Asha",1,150000),("Ravi",1,120000),("Priya",2,110000)]` by dept ascending, then salary descending.
5. Using `reduce`, compute the product of `[1, 2, 3, 4, 5]`.
6. Find and fix the bug: `def add_row(row, rows=[]): rows.append(row); return rows`.

**Next:** [06-strings-and-regex.md](06-strings-and-regex.md)
