# 17: Performance & Concurrency

## What you'll learn
- Big-O notation in practical terms
- Measuring before optimizing: `time.perf_counter`, `timeit`, `cProfile`
- Memory: generators, `__slots__`, measuring object sizes
- Common Python speed-ups (sets, built-ins, `join`, avoiding repeated work)
- Concurrency vs parallelism, and the **GIL**
- Threads (`ThreadPoolExecutor`) for I/O-bound work
- Processes (`ProcessPoolExecutor`) for CPU-bound work
- `asyncio` basics for many concurrent network calls
- When to stop optimizing Python and use Spark / SQL instead

---

## 1. Big-O in practice

Big-O describes **how the running time grows** as the input grows:
| Big-O | Name | Example | 1M items |
|---|---|---|---|
| O(1) | Constant | dict/set lookup, list index | instant |
| O(log n) | Logarithmic | binary search, B-tree index | ~20 steps |
| O(n) | Linear | one loop over the data, `x in list` | 1M steps |
| O(n log n) | Linearithmic | sorting | ~20M steps |
| O(n²) | Quadratic | a nested loop over the same data | 1 trillion steps 💥 |

```python
# O(n²): for each order, scan the whole customer list
for o in orders:
    for c in customers:
        if c["id"] == o["customer_id"]: ...

# O(n): build a dict once (O(m)), then do O(1) lookups
by_id = {c["id"]: c for c in customers}
for o in orders:
    c = by_id.get(o["customer_id"])
```
This is the **hash join** idea from Chapter 1 (file 08), done by hand.

---

## 2. Measure first

> "Premature optimization is the root of all evil." Profile, find the real bottleneck, and fix that.

```python
>>> import timeit
>>> data_list = list(range(10_000))
>>> data_set = set(data_list)
>>> t_list = timeit.timeit(lambda: 9_999 in data_list, number=1_000)
>>> t_set = timeit.timeit(lambda: 9_999 in data_set, number=1_000)
>>> t_list > t_set * 10                     # the set lookup is MUCH faster
True
```
```python
import time
start = time.perf_counter()
run_step()
print(f"step took {time.perf_counter() - start:.2f}s")     # or use the @timed decorator from file 10
```
```bash
python -m cProfile -s cumulative pipeline.py | head -30     # where is the time going?
python -m timeit "'-'.join(str(i) for i in range(1000))"
```
Also useful: `py-spy` (samples a running process), `memory_profiler` / `tracemalloc` (memory).

---

## 3. Practical speed-ups

| Slow | Faster | Why |
|---|---|---|
| `x in big_list` inside a loop | `x in big_set` | O(n) → O(1) |
| `s += piece` in a loop | `"".join(pieces)` | Avoids copying the string repeatedly |
| A manual loop to sum or count | `sum()`, `max()`, `Counter`, `any()` | The built-ins run in C |
| Rebuilding a regex or lookup every iteration | Build it once, outside the loop | Repeated work |
| `list.pop(0)` / `insert(0, x)` | `collections.deque` | O(n) → O(1) |
| Reading the whole file | Stream it line by line or in chunks | Memory |
| Row-by-row DB inserts | `executemany` / COPY / bulk load | Fewer round trips |
| pandas `apply` / `iterrows` | Vectorized operations | The work happens in C/NumPy |
| One API call at a time | A thread pool / async | Waits on I/O overlap |
| Python processing 100 GB | **Spark / SQL** | Distributed |

```python
>>> words = ["data"] * 5
>>> "-".join(words)
'data-data-data-data-data'
>>> sum(len(w) for w in words)
20
```

### Memory
```python
>>> import sys
>>> sys.getsizeof([0] * 1_000_000) // 1_000_000        # about 8 bytes per pointer, plus the int objects themselves
8
>>> class Point:
...     __slots__ = ("x", "y")          # no per-instance __dict__ → much less memory for millions of objects
...     def __init__(self, x, y):
...         self.x, self.y = x, y
...
>>> hasattr(Point(1, 2), "__dict__")
False
```
Generators (file 10), chunked reads (file 07) and `category` dtypes in pandas (file 15) are the big memory wins.

---

## 4. Concurrency vs parallelism, and the GIL

- **Concurrency:** handling many tasks by **switching** between them while they wait (one cook juggling several pots).
- **Parallelism:** actually doing several things **at the same instant** on multiple CPU cores (several cooks).

**The GIL (Global Interpreter Lock):** in standard CPython, **only one thread executes Python bytecode at a time**. So:
| Workload | Bottleneck | Use | Why |
|---|---|---|---|
| **I/O-bound**: API calls, downloads, DB queries, S3 reads | Waiting on the network or disk | **Threads** or **asyncio** | The GIL is released while waiting, so the waits overlap |
| **CPU-bound**: parsing, compression, heavy computation | The CPU | **Processes** (`multiprocessing`), or NumPy / Spark | Each process has its own interpreter and GIL |

> Python 3.13 has an experimental "free-threaded" build without the GIL, but the standard builds still have it. For now, assume the GIL exists.

---

## 5. Threads for I/O-bound work

```python
>>> import time
>>> from concurrent.futures import ThreadPoolExecutor, as_completed
>>> def fetch(page):                      # pretend API call: 0.2 s of waiting on the network
...     time.sleep(0.2)
...     return {"page": page, "rows": 100}
...
>>> start = time.perf_counter()
>>> with ThreadPoolExecutor(max_workers=5) as pool:
...     results = list(pool.map(fetch, range(1, 11)))        # 10 calls, 5 at a time
...
>>> elapsed = time.perf_counter() - start
>>> len(results), sum(r["rows"] for r in results), elapsed < 1.0     # ~0.4 s instead of ~2 s sequentially
(10, 1000, True)
```
**Error handling with `as_completed`** (process the results as they finish, and catch failures per task):
```python
>>> def flaky(page):
...     if page == 3:
...         raise ConnectionError("timeout on page 3")
...     return page
...
>>> ok, failed = [], []
>>> with ThreadPoolExecutor(max_workers=4) as pool:
...     futures = {pool.submit(flaky, p): p for p in range(1, 6)}
...     for fut in as_completed(futures):
...         page = futures[fut]
...         try:
...             ok.append(fut.result())                       # re-raises the task's exception here
...         except ConnectionError as e:
...             failed.append((page, str(e)))
...
>>> sorted(ok), failed
([1, 2, 4, 5], [(3, 'timeout on page 3')])
```
- Keep `max_workers` modest (5–20) and **respect the API's rate limits**.
- Use one `requests.Session` per thread, or a thread-safe client.
- Don't share mutable state between threads without a `threading.Lock`. Return results instead.

---

## 6. Processes for CPU-bound work

```python
# cpu_work.py
from concurrent.futures import ProcessPoolExecutor
import hashlib

def hash_chunk(lines: list[str]) -> list[str]:          # CPU-heavy: runs in a separate process
    return [hashlib.sha256(l.encode()).hexdigest() for l in lines]

if __name__ == "__main__":                               # REQUIRED on macOS/Windows for multiprocessing
    chunks = [[f"row-{i}-{j}" for j in range(100_000)] for i in range(8)]
    with ProcessPoolExecutor() as pool:                  # defaults to the number of CPU cores
        results = list(pool.map(hash_chunk, chunks))
    print(sum(len(r) for r in results))                  # 800000
```
**Costs:** starting processes takes time, and the data is **pickled** (serialized) between processes. So only send work that is big enough, and pass data in chunks. Functions must be importable at module level (no lambdas).

---

## 7. asyncio (overview)

`asyncio` runs thousands of I/O tasks concurrently in **one thread**, using `async`/`await`:
```python
>>> import asyncio
>>> async def fetch(page):
...     await asyncio.sleep(0.1)                 # a non-blocking wait (a real call would be `await client.get(...)`)
...     return page * 10
...
>>> async def main():
...     sem = asyncio.Semaphore(3)               # at most 3 requests in flight (rate limiting)
...     async def limited(p):
...         async with sem:
...             return await fetch(p)
...     return await asyncio.gather(*(limited(p) for p in range(1, 7)))
...
>>> asyncio.run(main())
[10, 20, 30, 40, 50, 60]
```
In real code, use an async HTTP client (`httpx.AsyncClient`, `aiohttp`). **Threads are usually simpler** for data engineering scripts. Reach for asyncio when you need very high concurrency (thousands of calls) or when a library is async-native.

---

## 8. When to stop optimizing Python

| Situation | Better tool |
|---|---|
| Joining or aggregating GBs of data | SQL in the warehouse, or **Spark** |
| Transforming 100M+ rows | **PySpark** (distributed, optimized by Catalyst) |
| Fast single-machine analytics on files | DuckDB, Polars |
| Numeric array maths | NumPy (vectorized) |
| Python UDFs in Spark | Built-in Spark functions, or pandas UDFs |

**Push the work to the engine that's built for it.** A data engineer's skill is choosing where the computation happens, not micro-optimizing Python loops.

---

## In PySpark
- Spark gives you **parallelism across machines**: you write DataFrame code, and Spark splits it into tasks on many cores and executors. You rarely use threads or processes inside Spark code.
- On the **driver**, threads are sometimes used to launch several independent Spark jobs at once (e.g. ingesting 20 small tables concurrently); Spark's scheduler handles them.
- Big-O still matters: a cross join or skewed join in Spark is the distributed version of an O(n²) loop.

## Common mistakes
1. Optimizing without measuring
2. Threads for CPU-bound work (no speed-up, because of the GIL)
3. Processes for tiny tasks (the overhead dominates)
4. Unbounded concurrency (hammering an API, getting banned)
5. Forgetting `if __name__ == "__main__":` with multiprocessing
6. Shared mutable state across threads without locks
7. Rewriting Spark-sized problems in plain Python

## Interview questions
1. What's the time complexity of a dict lookup? Of a list search? Of sorting?
2. What is the GIL? How does it affect threads?
3. Threads vs processes vs asyncio: when do you use each?
4. How would you speed up downloading 10,000 files from an API?
5. How do you find the slow part of a Python script?
6. Why are generators memory-efficient?
7. Concurrency vs parallelism?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#17-performance-and-concurrency))
1. Time `x in list` vs `x in set` for 100,000 items with `timeit`.
2. Rewrite an O(n²) "find the orders whose customer exists" loop as O(n).
3. Use a `ThreadPoolExecutor` to "fetch" the 3 `api_orders_page*.json` files concurrently (reading the files is the I/O), and combine the records.
4. Explain whether threads would speed up (a) compressing 50 large files and (b) calling 50 slow APIs, and why.
5. Profile the generator pipeline from file 10 with `cProfile`, and name the most expensive function.

**Next:** [18-mini-project-etl.md](18-mini-project-etl.md)
