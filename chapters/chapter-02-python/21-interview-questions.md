# 21: Python Interview Questions (with answers)

> Answer out loud: definition → small example → why it matters in data engineering.

---

## A. Language basics

**1. Is Python compiled or interpreted?**
Both, in a sense: CPython compiles source to bytecode (`.pyc`), which the interpreter's virtual machine executes. There's no separate build step for you to run.

**2. Mutable vs immutable types?**
Immutable: int, float, str, bool, tuple, frozenset, None (they can't change in place). Mutable: list, dict, set and most objects. This matters for dict keys (they must be hashable, so immutable), default arguments and shared references.

**3. `is` vs `==`?**
`==` compares values; `is` checks whether two names point to the same object. Use `is` only for `None` (and other singletons).

**4. What is dynamic typing? Strong vs weak typing?**
Types are checked at runtime and a variable can point to any type (dynamic). Python is also **strongly** typed: `"5" + 5` raises a TypeError instead of converting silently.

**5. Which values are falsy?**
`False, None, 0, 0.0, "", [], {}, set(), ()`. Watch out for `value or default` when 0 or "" is a valid value.

**6. Why is `0.1 + 0.2 != 0.3`? How do you handle money?**
Binary floating point can't represent 0.1 exactly. Use `decimal.Decimal` (and DECIMAL columns in SQL and Spark), or integer paise.

**7. What do `/`, `//` and `%` do?**
True division (always a float), floor division, remainder. `-7 // 2 == -4`.

**8. What are f-strings?**
Formatted string literals: `f"{amount:,.2f}"`. They're readable and fast.

## B. Data structures

**9. List vs tuple vs set vs dict?**
List: ordered, mutable, duplicates allowed. Tuple: ordered, immutable, hashable. Set: unique, unordered, fast membership. Dict: key → value, insertion-ordered, fast lookups.

**10. Why can a tuple be a dict key but not a list?**
Keys must be hashable, meaning their hash never changes. Lists are mutable, so they're unhashable.

**11. Time complexity of `x in list` vs `x in set`?**
O(n) vs O(1) on average. Converting a lookup list to a set is the most common performance fix.

**12. How do you remove duplicates while preserving order?**
`list(dict.fromkeys(items))`.

**13. How do you merge two dicts?**
`{**a, **b}` or `a | b` (3.9+). The right-hand dict wins on conflicts.

**14. Shallow vs deep copy?**
A shallow copy (`copy()`, `[:]`) creates a new container whose nested objects are shared. A deep copy (`copy.deepcopy`) copies everything recursively.

**15. What are `Counter`, `defaultdict` and `deque` used for?**
Counting; automatic defaults when grouping; O(1) appends and pops at both ends (queues, sliding windows).

**16. How do you sort a list of dicts by several keys?**
`sorted(rows, key=lambda r: (r["dept"], -r["salary"]))`. Python's sort is stable.

**17. List comprehension vs generator expression?**
`[...]` builds the whole list in memory; `(...)` produces values lazily, one at a time. Use generators for big data.

## C. Functions

**18. What are `*args` and `**kwargs`?**
Variable numbers of positional arguments (a tuple) and keyword arguments (a dict). They're also used to unpack when calling.

**19. Explain the mutable default argument problem.**
Defaults are evaluated once, at definition time, so `def f(x, l=[])` shares one list across calls. Use `None` and create the list inside the function.

**20. What is a lambda?**
An anonymous single-expression function, typically used for `key=` and callbacks.

**21. What is a closure?**
An inner function that remembers variables from its enclosing scope (e.g. a filter factory).

**22. What is the LEGB rule?**
The name lookup order: Local → Enclosing → Global → Built-in.

**23. What is a pure function, and why does it matter for pipelines?**
Same input → same output, with no side effects. Pure functions are easy to test, safe to retry and parallelize: the basis of reliable transformations.

**24. Are type hints enforced?**
No. They're for readers, IDEs and static checkers (mypy). Validate at runtime explicitly (or with pydantic).

**25. `map`/`filter` vs comprehensions?**
Same idea; comprehensions are usually more readable in Python. The `map`/`filter` style appears in PySpark RDDs.

## D. Advanced features

**26. Iterable vs iterator vs generator?**
An iterable can be looped over. An iterator produces the next value and keeps its position (single use). A generator is an iterator created by a function containing `yield`, or by a generator expression.

**27. `yield` vs `return`?**
`return` ends the function with a value. `yield` produces a value and pauses; execution resumes on the next `next()`.

**28. Why are generators useful in data engineering?**
They stream records with constant memory (huge files, paginated APIs), and you can chain them into lazy pipelines, like Spark's lazy evaluation.

**29. What is a decorator? Give a data engineering example.**
A function that wraps another function to add behaviour: `@retry`, `@timed`, `@log_calls`. Airflow's `@task` and Spark's `@udf` are decorators.

**30. Why use `functools.wraps`?**
It keeps the wrapped function's name, docstring and signature, which matters for debugging, logging and frameworks.

**31. What is a context manager?**
An object used with `with` that guarantees setup and cleanup (`__enter__`/`__exit__`, or `@contextmanager`). Examples: files, DB transactions, locks, temp dirs.

**32. `@staticmethod` vs `@classmethod`?**
A staticmethod receives no `self` or `cls` (a plain function in the class namespace). A classmethod receives `cls`, which is often used for alternative constructors (`Config.from_file`).

**33. What does `@dataclass` give you?**
An auto-generated `__init__`, `__repr__` and `__eq__` (plus ordering and immutability with `order=True` / `frozen=True`), `field(default_factory=…)`, and validation in `__post_init__`.

**34. `__repr__` vs `__str__`?**
`__repr__` is unambiguous, for developers (REPL, logs). `__str__` is readable, for users (`print`).

**35. What is the GIL?**
The Global Interpreter Lock lets only one thread run Python bytecode at a time in CPython. Threads help with I/O-bound work; CPU-bound work needs processes (or native libraries, or Spark).

**36. Threads vs processes vs asyncio?**
Threads: simple concurrency for I/O. Processes: true parallelism for CPU work (pickling overhead). asyncio: thousands of concurrent I/O tasks in one thread.

## E. Errors, files, config

**37. Explain try / except / else / finally.**
try = risky code; except = handle specific errors; else = runs only if there was no exception; finally = always runs (cleanup).

**38. Why is a bare `except:` bad?**
It catches everything (even KeyboardInterrupt and typos), hides bugs and silently loses data. Catch specific exceptions, log them, and re-raise what you can't handle.

**39. How do you handle bad records without failing the whole job?**
The quarantine/dead-letter pattern: catch per-record errors, write the bad rows with reasons to a reject location, keep processing, and fail if the reject rate exceeds a threshold.

**40. How do you implement retries correctly?**
Retry only transient errors (timeouts, 429, 5xx), with exponential backoff plus jitter and a maximum number of attempts, and only for idempotent operations.

**41. Why use `logging` instead of `print`?**
Levels, timestamps, module names, configurable output (files, cloud), tracebacks with `logger.exception`, and verbosity you can change without code changes.

**42. How do you read a 50 GB file in Python?**
Stream it: `for line in f`, `csv.DictReader` over the file object, `pd.read_csv(chunksize=…)`, or generators. Never `f.read()`. Or use Spark.

**43. `json.load` vs `json.loads`?**
`load` reads from a file object; `loads` parses a string. (The same goes for `dump` / `dumps`.)

**44. CSV vs JSON vs Parquet?**
CSV: simple and human-readable, but untyped. JSON/JSONL: nested data, APIs and logs. Parquet: columnar, typed and compressed, the standard for analytics and lakes.

**45. Why must you not parse CSV with `split(",")`?**
Quoted fields can contain commas, quotes and newlines. Use the `csv` module.

**46. How do you manage configuration and secrets?**
Layered config (defaults → file → env vars → CLI), typed validation at startup, and secrets from a secret manager or env vars, never from code, Git or logs.

**47. What does `if __name__ == "__main__":` do?**
It runs the block only when the file is executed directly, not when it's imported. That makes a module importable and testable.

**48. Module vs package?**
A module is a `.py` file; a package is a folder of modules (traditionally with `__init__.py`), imported with dotted paths.

**49. What is a virtual environment?**
An isolated Python installation with its own packages for each project, which avoids version conflicts. Tools: venv, uv, poetry.

## F. Data engineering-specific

**50. How would you ingest data from a paginated, rate-limited API?**
A session with timeouts and auth from secrets; loop over the pages/cursor with a stop condition; retry 429/5xx with backoff (honouring Retry-After); land the raw JSON in Bronze with metadata; make it incremental with a watermark updated only after success; make the load idempotent (MERGE).

**51. How do you make a Python pipeline idempotent?**
Upserts/MERGE on business keys, partition overwrites, tracking processed files, and updating watermarks only after a successful commit.

**52. How do you prevent SQL injection?**
Parameterized queries (`cursor.execute(sql, params)`); allow-lists for dynamic identifiers.

**53. How do you test a data pipeline?**
Unit tests for pure transformation functions (pytest, parametrize); integration tests with temp files and an in-memory/test DB; mocks for APIs; end-to-end tests on sample data; plus data-quality checks on every run.

**54. pandas vs PySpark?**
pandas is single machine, in memory and eager: great up to a few GB. PySpark is distributed and lazy: for big data and production lakehouses. Similar APIs; PySpark DataFrames are immutable.

**55. Why are Python UDFs slow in Spark?**
Each row is serialized between the JVM and Python and processed one at a time. Prefer built-in functions, or vectorized pandas UDFs.

**56. What happens if you call `collect()` or `toPandas()` on a huge DataFrame?**
All the data moves to the driver's memory → an out-of-memory crash. Aggregate or sample first, or write to storage.

**57. How do you handle time zones in pipelines?**
Make timestamps aware at ingestion, store and compute in UTC, convert only for display, use named zones (DST), and set Spark's session time zone explicitly.

**58. How do you detect schema drift?**
Compare the incoming columns and types against the expected schema (set differences) and alert or fail on unexpected changes. Delta/Auto Loader have schema evolution modes, plus a rescued-data column.

**59. How would you speed up a slow Python script?**
Measure (cProfile); fix the algorithm (sets and dicts instead of nested loops); use built-ins and vectorization; stream instead of loading everything; batch the I/O; threads for I/O and processes for CPU; or move the work to SQL or Spark.

**60. Walk me through a Python project you built.**
Use your [mini project](18-mini-project-etl.md) story: the problem → architecture → the quarantine, idempotency, quality checks and logging → tests → how it would scale.

---

**61. How do you load embeddings into a vector database from Python, and keep it in sync?**
Read the source rows in batches, call the embedding model per batch (with retries and rate limits, as for any API), then upsert into the vector store with a stable id taken from the source key (for example `dish_id`), so reruns overwrite instead of duplicating. Store metadata (name, price, updated_at) as the payload so searches can filter. Use a watermark or CDC to re-embed only changed rows, delete vectors whose source rows were deleted, and re-embed everything when the embedding model changes. The client is `qdrant-client` (`client.upsert(...)`) for Qdrant, or plain psycopg with `INSERT ... ON CONFLICT` for pgvector.

## Coding questions you should be able to write in under 10 minutes
1. Word frequency (top N) from a text
2. Group records by a key into a dict of lists
3. Flatten a nested dict / JSON
4. Dedupe records keeping the latest per key (by timestamp)
5. Merge two sorted lists
6. Find duplicates in a list
7. Validate and parse dates in several formats
8. Read a CSV, filter rows, write a new CSV
9. Paginate an API (with a fake fetch function)
10. A retry decorator
11. A generator that reads a file in batches
12. Two-sum / anagram check / palindrome / balanced brackets (classic DSA warm-ups)

(Most of these are solved in [20-solutions.md](20-solutions.md).)

---

**Next:** [22: 5-Week Practice Plan & Completion Checklist](22-practice-plan-and-checklist.md)
