# 08: Errors, Exceptions & Logging ⭐

> Experienced data engineers are judged on **what happens when things go wrong**: bad records, flaky APIs, missing files. This file teaches you to fail safely, retry smartly and leave a clear trail in the logs.

## What you'll learn
- How exceptions work: `try` / `except` / `else` / `finally`
- Catching specific exceptions (and why a bare `except:` is dangerous)
- Raising exceptions and creating custom exception classes
- The dead-letter / quarantine pattern for bad records
- Retries with exponential backoff
- The `logging` module: levels, formatters, handlers, file logs, structured logs
- Assertions and when not to use them

---

## 1. What is an exception?

When Python hits an error at runtime, it **raises an exception**. If nothing catches it, the program stops with a traceback.
```python
>>> int("12a")
Traceback (most recent call last):
  ...
ValueError: invalid literal for int() with base 10: '12a'
```
You can **catch** it and decide what to do:
```python
>>> def parse_amount(raw):
...     try:
...         return int(raw)
...     except ValueError:
...         return None
...
>>> parse_amount("60800"), parse_amount("12a"), parse_amount("")
(60800, None, None)
```

---

## 2. try / except / else / finally

```python
>>> def read_count(path):
...     try:
...         f = open(path, encoding="utf-8")
...     except FileNotFoundError as e:          # handle the specific error; `e` is the exception object
...         print(f"missing file: {e.filename}")
...         return -1
...     else:                                   # runs only if NO exception happened in try
...         with f:
...             return sum(1 for _ in f)
...     finally:                                # ALWAYS runs: cleanup, metrics, "done" messages
...         print("checked", path)
...
>>> read_count("practice-data/orders.csv")
checked practice-data/orders.csv
13
>>> read_count("practice-data/nope.csv")
missing file: practice-data/nope.csv
checked practice-data/nope.csv
-1
```
| Block | Runs when |
|---|---|
| `try` | Always (the risky code) |
| `except X` | An exception of type X (or a subclass of it) is raised |
| `else` | The `try` block finished without an exception |
| `finally` | Always, even after `return` or an uncaught exception |

### Catching several types
```python
>>> def to_number(value):
...     try:
...         return float(value)
...     except (TypeError, ValueError):         # a tuple of types
...         return None
...
>>> to_number("19.5"), to_number(None), to_number("abc")
(19.5, None, None)
```

### The exception hierarchy (partial)
```
BaseException
 ├── KeyboardInterrupt, SystemExit        ← don't catch these
 └── Exception                            ← catch from here down
      ├── ValueError        (right type, bad value: int("12a"))
      ├── TypeError         (wrong type: "a" + 1)
      ├── KeyError / IndexError  (both are LookupError)
      ├── FileNotFoundError / PermissionError  (both are OSError)
      ├── ZeroDivisionError (an ArithmeticError)
      ├── json.JSONDecodeError (a subclass of ValueError)
      └── requests.exceptions.RequestException → Timeout, ConnectionError, HTTPError
```

### ⚠️ Don't swallow errors
```python
# ❌ TERRIBLE: hides every bug (even typos and Ctrl+C), and the pipeline "succeeds" with missing data
try:
    load_orders()
except:
    pass

# ❌ Still bad: catches everything and loses the information
try:
    load_orders()
except Exception:
    print("error")

# ✅ Catch what you expect, log it with the traceback, and re-raise if you can't handle it
try:
    load_orders()
except FileNotFoundError:
    logger.warning("No file today; skipping run")
except Exception:
    logger.exception("Load failed")        # logs the message + the full traceback
    raise                                  # let the orchestrator (Airflow) mark the task as failed
```
**A pipeline that fails loudly is better than one that silently loads partial data.** Silent failures become wrong dashboards.

---

## 3. Raising exceptions

```python
>>> def validate_order(order):
...     if order.get("amount") is None:
...         raise ValueError(f"order {order.get('order_id')}: amount is missing")
...     if order["amount"] < 0:
...         raise ValueError(f"order {order['order_id']}: negative amount {order['amount']}")
...     return True
...
>>> validate_order({"order_id": 9, "amount": None})
Traceback (most recent call last):
  ...
ValueError: order 9: amount is missing
```
**Write error messages that help at 3 a.m.:** say which record, which field, what value, and what was expected.

### Custom exceptions
```python
>>> class PipelineError(Exception):
...     """Base class for all errors in our pipeline."""
...
>>> class DataQualityError(PipelineError):
...     def __init__(self, message, bad_rows=0):
...         super().__init__(message)
...         self.bad_rows = bad_rows
...
>>> try:
...     raise DataQualityError("too many rejected rows", bad_rows=3)
... except PipelineError as e:                 # catching the base class catches its subclasses too
...     print(type(e).__name__, "-", e, "- bad rows:", e.bad_rows)
...
DataQualityError - too many rejected rows - bad rows: 3
```

### Exception chaining
```python
try:
    config = json.load(open("config.json"))
except json.JSONDecodeError as e:
    raise PipelineError("config.json is not valid JSON") from e     # keeps the original cause in the traceback
```

---

## 4. ⭐ The quarantine (dead-letter) pattern

**Don't let one bad row kill a million-row load, and don't silently drop it either.** Route bad records to a reject list or file, with the reason:
```python
>>> import csv
>>> def clean_row(row):
...     """Return a cleaned order dict, or raise ValueError with a reason."""
...     amount = row["amount"].strip()
...     if not amount:
...         raise ValueError("amount is empty")
...     return {"order_id": int(row["order_id"]), "amount": int(amount),
...             "status": row["status"].strip().upper()}
...
>>> good, rejects = [], []
>>> with open("practice-data/orders.csv", newline="", encoding="utf-8") as f:
...     for line_no, row in enumerate(csv.DictReader(f), start=2):    # line 1 is the header
...         try:
...             good.append(clean_row(row))
...         except (ValueError, KeyError) as e:
...             rejects.append({"line": line_no, "order_id": row.get("order_id"), "error": str(e)})
...
>>> len(good)
10
>>> for r in rejects:
...     print(r)
...
{'line': 11, 'order_id': '9', 'error': 'amount is empty'}
{'line': 13, 'order_id': '11', 'error': "invalid literal for int() with base 10: '12a'"}
```
(Order 10's bad date and the duplicate order 8 aren't caught yet, because we don't validate dates or check for duplicates. File 12 adds that, and the mini project combines everything.)

**Then decide with a threshold:**
```python
reject_rate = len(rejects) / (len(good) + len(rejects))
if reject_rate > 0.05:                     # more than 5% bad → something is wrong upstream: stop
    raise DataQualityError(f"reject rate {reject_rate:.1%} exceeds 5%", bad_rows=len(rejects))
```
Spark has the same idea built in: `badRecordsPath`, `mode=PERMISSIVE` with `_corrupt_record`, and DLT expectations.

---

## 5. Retries with exponential backoff

Network calls fail temporarily (timeouts, HTTP 429 "Too Many Requests", 503). **Retry transient errors, with growing waits plus random jitter. Never retry bad input.**
```python
>>> import random, time
>>> class TransientError(Exception):
...     pass
...
>>> def retry(func, attempts=4, base_delay=0.01, retry_on=(TransientError,)):
...     for attempt in range(1, attempts + 1):
...         try:
...             return func()
...         except retry_on as e:
...             if attempt == attempts:
...                 raise                                       # give up: re-raise the last error
...             delay = base_delay * 2 ** (attempt - 1) + random.uniform(0, base_delay)
...             print(f"attempt {attempt} failed ({e}); retrying")
...             time.sleep(delay)
...
>>> calls = {"n": 0}
>>> def flaky_api():
...     calls["n"] += 1
...     if calls["n"] < 3:
...         raise TransientError("503 Service Unavailable")
...     return {"status": "ok"}
...
>>> retry(flaky_api)
attempt 1 failed (503 Service Unavailable); retrying
attempt 2 failed (503 Service Unavailable); retrying
{'status': 'ok'}
```
Waits: 1 s → 2 s → 4 s → 8 s (doubling) plus jitter, so a thousand clients don't all retry at the same instant. In real projects, use the `tenacity` library, or the retry support built into `requests`/`urllib3` (file 13). File 10 turns this into a reusable `@retry` decorator.

---

## 6. ⭐ Logging (not print)

| | `print` | `logging` |
|---|---|---|
| Severity levels | ❌ | ✅ DEBUG / INFO / WARNING / ERROR / CRITICAL |
| Timestamps, module, line | ❌ | ✅ |
| Turn verbosity up or down without code changes | ❌ | ✅ |
| Send to a file, the console, cloud log systems | ❌ | ✅ (handlers) |
| Tracebacks | Manual | `logger.exception()` |

### Levels
| Level | Use for |
|---|---|
| `DEBUG` | Details for developers (row-level info, variable values) |
| `INFO` | Normal milestones: "extracted 12 rows", "loaded 8 rows" |
| `WARNING` | Unexpected but handled: "2 rows rejected", "retrying" |
| `ERROR` | A step failed |
| `CRITICAL` | The whole application can't continue |

### Basic usage
```python
>>> import logging, sys
>>> logging.basicConfig(level=logging.INFO, stream=sys.stdout, force=True,
...                     format="%(levelname)s %(name)s: %(message)s")
>>> logger = logging.getLogger("orders_pipeline")     # one named logger per module: getLogger(__name__)
>>> logger.debug("row-level detail")                  # hidden: below INFO
>>> logger.info("extracted %d rows from %s", 12, "orders.csv")    # %-style args: formatted only if emitted
INFO orders_pipeline: extracted 12 rows from orders.csv
>>> logger.warning("rejected %d rows", 3)
WARNING orders_pipeline: rejected 3 rows
>>> try:
...     1 / 0
... except ZeroDivisionError:
...     logger.error("calculation failed")
...
ERROR orders_pipeline: calculation failed
```
Use `logger.exception("...")` inside an `except` block to include the full traceback automatically.

### A production setup: console + file, with timestamps
```python
import logging
from logging.handlers import RotatingFileHandler

def setup_logging(level: str = "INFO", log_file: str = "pipeline.log") -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s:%(lineno)d  %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    file = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3)   # rotates at 5 MB, keeps 3 old files
    file.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers = [console, file]

setup_logging("INFO")
log = logging.getLogger(__name__)
log.info("pipeline started run_id=%s", "a1")
# 2026-03-01 09:00:01,123 INFO     __main__:16  pipeline started run_id=a1
```
- Call the setup **once**, at the program's entry point. Library modules only do `logger = logging.getLogger(__name__)`.
- Make the level configurable (an env var or CLI flag: `--log-level DEBUG`).
- **Never log secrets** (passwords, tokens, full card numbers) or unnecessary personal data.

### Structured (JSON) logs
Cloud log tools (CloudWatch, Azure Monitor, Datadog) search JSON logs easily:
```python
import json, logging
class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({"ts": self.formatTime(record), "level": record.levelname,
                           "logger": record.name, "msg": record.getMessage(),
                           **getattr(record, "ctx", {})})
log.info("loaded", extra={"ctx": {"rows": 8, "table": "orders", "run_id": "a1"}})
# {"ts": "...", "level": "INFO", "logger": "...", "msg": "loaded", "rows": 8, "table": "orders", "run_id": "a1"}
```

### What to log in a pipeline run
Run start and end with a **run id** and parameters; rows read, rejected and written per step; the duration of each step; retries and warnings; failures with the traceback. These numbers are what you'll check when someone says "yesterday's numbers look wrong".

---

## 7. Assertions

```python
>>> def average(values):
...     assert len(values) > 0, "values must not be empty"
...     return sum(values) / len(values)
...
>>> average([])
Traceback (most recent call last):
  ...
AssertionError: values must not be empty
```
`assert` is for **internal sanity checks and tests**. It is **disabled when Python runs with `-O`**, so **never use it for data validation** in pipelines. Raise a proper exception instead.

---

## In PySpark / Databricks
- Driver-side errors (a wrong path, bad SQL) raise exceptions like `AnalysisException` in your notebook. Catch them as specifically as you can (`pyspark.errors`).
- Executor errors appear wrapped in a long Java stack trace. Scroll to the **"Caused by:"** or the Python traceback part.
- Databricks job logs capture stdout/stderr and the `logging` output. Use logging with run ids.
- `dbutils.notebook.exit(json.dumps(summary))` returns run metrics to the caller or orchestrator.

## Common mistakes
1. A bare `except:` or `except Exception: pass`
2. Catching an exception and continuing silently, so data gets lost
3. Retrying non-transient errors (bad credentials, a 400 Bad Request)
4. Retrying without backoff (it hammers the struggling service)
5. `print` instead of `logging` in production
6. Logging secrets
7. Using `assert` for validation
8. Vague error messages ("error occurred")

## Interview questions
1. Explain try / except / else / finally.
2. Why is `except:` bad?
3. How do you create a custom exception?
4. How would you handle bad records in a file without failing the whole job?
5. How do you implement retries? What is exponential backoff with jitter?
6. Why use logging instead of print? What are the log levels?
7. When does `finally` run?
8. What's the difference between `raise` and `raise ... from e`?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#08-errors-and-logging))
1. Write `safe_int(value, default=None)` that handles `None`, `""`, `"12a"` and `" 42 "`.
2. Write `load_json(path)` that raises a custom `ConfigError` with a clear message for a missing file **or** invalid JSON, chaining the original exception.
3. Parse `practice-data/app.log`: count the lines per level, and print every ERROR line.
4. Write a `retry` function that retries only on `ConnectionError`, with at most 3 attempts, logging a warning on each retry.
5. Make the quarantine example from section 4 also reject unknown statuses (only DELIVERED, SHIPPED, CANCELLED and PENDING are allowed) and stop when more than 25% of rows are rejected.

**Next:** [09-oop-and-dataclasses.md](09-oop-and-dataclasses.md)
