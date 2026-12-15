# 03: Control Flow & Comprehensions

## What you'll learn
- `if` / `elif` / `else` and the conditional expression
- `for` loops over lists, strings, dicts and files, plus `range`, `enumerate`, `zip`
- `while` loops, `break`, `continue`, and the `for … else` clause
- `match` (structural pattern matching, 3.10+)
- List, dict and set comprehensions, plus generator expressions
- Writing loops that process records like a mini pipeline

---

## 1. if / elif / else

Python uses **indentation** (4 spaces) to define blocks. No braces `{}`.
```python
>>> amount = 19000
>>> if amount >= 50000:
...     size = "Big"
... elif amount >= 10000:
...     size = "Medium"
... else:
...     size = "Small"
...
>>> size
'Medium'
```
Just like SQL `CASE WHEN`: checked top to bottom, and the first match wins.

**Conditional expression (one-line if):**
```python
>>> status = "delivered"
>>> label = "done" if status.upper() == "DELIVERED" else "pending"
>>> label
'done'
```

**Guard clauses** (exit early) keep code flat and readable:
```python
def process(order):
    if order is None:
        return None
    if order["status"] == "CANCELLED":
        return None
    # … main logic here, not nested three levels deep
    return order["amount"]
```

---

## 2. for loops

A `for` loop iterates over **any iterable**: list, string, dict, file, range, generator…
```python
>>> for status in ["DELIVERED", "SHIPPED", "CANCELLED"]:
...     print(status.title())
...
Delivered
Shipped
Cancelled
```

### range
```python
>>> list(range(5))            # 0..4 (the stop is excluded)
[0, 1, 2, 3, 4]
>>> list(range(2, 10, 3))     # start, stop, step
[2, 5, 8]
>>> list(range(5, 0, -1))     # counting down
[5, 4, 3, 2, 1]
```

### enumerate: index + value (no manual counters!)
```python
>>> rows = ["header", "row-a", "row-b"]
>>> for i, row in enumerate(rows, start=1):
...     print(i, row)
...
1 header
2 row-a
3 row-b
```

### zip: walk several lists in parallel
```python
>>> names = ["Asha", "Ravi", "Meena"]
>>> salaries = [150000, 120000, 120000]
>>> for name, sal in zip(names, salaries):
...     print(f"{name}: {sal}")
...
Asha: 150000
Ravi: 120000
Meena: 120000
>>> dict(zip(["id", "name"], [101, "Asha"]))     # build a record from header + values
{'id': 101, 'name': 'Asha'}
```
> `zip` stops at the **shortest** list. Use `zip(a, b, strict=True)` (3.10+) to raise an error when the lengths differ. That's useful for catching CSV rows with missing columns.

### Looping over a dict
```python
>>> order = {"order_id": 1, "amount": 60800, "status": "DELIVERED"}
>>> for key, value in order.items():
...     print(key, "=", value)
...
order_id = 1
amount = 60800
status = DELIVERED
```

---

## 3. while, break, continue

```python
>>> attempt = 0
>>> while attempt < 3:              # e.g. retrying a failing API call
...     attempt += 1
...     print("attempt", attempt)
...
attempt 1
attempt 2
attempt 3
```
- `break` exits the loop immediately
- `continue` skips to the next iteration

```python
>>> amounts = ["60800", "", "12a", "7000", "STOP", "500"]
>>> total = 0
>>> for a in amounts:
...     if a == "STOP":
...         break                    # stop processing completely
...     if not a.isdigit():
...         continue                 # skip bad or empty values
...     total += int(a)
...
>>> total
67800
```

### for … else (rarely known, sometimes asked)
The `else` block runs only if the loop finished **without** `break`:
```python
>>> for order_id in [1, 2, 3]:
...     if order_id == 99:
...         print("found")
...         break
... else:
...     print("order 99 not found")
...
order 99 not found
```

---

## 4. match: structural pattern matching (3.10+)

```python
def describe(event):
    match event:
        case {"event": "purchase", "amount": amt}:
            return f"purchase of {amt}"
        case {"event": "page_view", "page": page}:
            return f"viewed {page}"
        case {"event": str(name)}:
            return f"other event: {name}"
        case _:
            return "malformed event"

print(describe({"event": "purchase", "amount": 60800}))   # purchase of 60800
print(describe({"event": "page_view", "page": "/home"}))  # viewed /home
print(describe({"foo": 1}))                               # malformed event
```
Useful for routing JSON events by shape. A plain `if/elif` chain is also fine.

---

## 5. ⭐ Comprehensions: compact, fast loops that build collections

### List comprehension
```
[ expression   for item in iterable   if condition ]
   what to keep     loop                 optional filter
```
```python
>>> amounts = [60800, 800, 12000, 7000, 19000]
>>> [a * 2 for a in amounts]
[121600, 1600, 24000, 14000, 38000]
>>> [a for a in amounts if a >= 10000]             # filter
[60800, 12000, 19000]
>>> ["Big" if a >= 50000 else "Small" for a in amounts]   # if/else goes BEFORE the for
['Big', 'Small', 'Small', 'Small', 'Small']
```
The equivalent loop:
```python
result = []
for a in amounts:
    if a >= 10000:
        result.append(a)
```

### Dict and set comprehensions
```python
>>> names = ["Asha", "Ravi", "Meena"]
>>> {n: len(n) for n in names}
{'Asha': 4, 'Ravi': 4, 'Meena': 5}
>>> statuses = ["DELIVERED", "delivered ", "Shipped", "SHIPPED"]
>>> sorted({s.strip().upper() for s in statuses})    # set → unique values
['DELIVERED', 'SHIPPED']
>>> prices = {"Laptop": 60000, "Mouse": 800}
>>> {k: v * 1.1 for k, v in prices.items() if v > 1000}   # transform + filter a dict
{'Laptop': 66000.0}
```

### Nested comprehension (flattening)
```python
>>> orders = [{"id": 1, "items": ["Laptop", "Mouse"]}, {"id": 5, "items": ["Desk", "Chair"]}]
>>> [item for o in orders for item in o["items"]]        # read it as two nested for-loops, left to right
['Laptop', 'Mouse', 'Desk', 'Chair']
>>> [(o["id"], item) for o in orders for item in o["items"]]   # like Spark's explode()
[(1, 'Laptop'), (1, 'Mouse'), (5, 'Desk'), (5, 'Chair')]
```

### Generator expression: lazy, memory-friendly
Use **parentheses** instead of brackets. Values are produced one at a time, never stored as a full list:
```python
>>> sum(a for a in amounts if a >= 10000)
91800
>>> any(a > 50000 for a in amounts), all(a > 0 for a in amounts)
(True, True)
```
For a 10 GB file, `sum(len(line) for line in open(path))` uses almost no memory, while a list comprehension would load everything into RAM. File 10 covers generators fully.

**Readability rule:** if a comprehension needs more than one `if`, or nested logic you have to think about, write a normal loop.

---

## 6. Putting it together: a mini record-processing loop
```python
>>> raw = [
...     {"order_id": "1", "amount": "60800", "status": "DELIVERED"},
...     {"order_id": "2", "amount": "",      "status": "delivered"},
...     {"order_id": "3", "amount": "12a",   "status": "SHIPPED"},
...     {"order_id": "4", "amount": "7000",  "status": "CANCELLED"},
... ]
>>> clean, rejected = [], []
>>> for row in raw:
...     amt = row["amount"].strip()
...     if not amt.isdigit():
...         rejected.append(row["order_id"])
...         continue
...     clean.append({"order_id": int(row["order_id"]), "amount": int(amt),
...                   "status": row["status"].strip().upper()})
...
>>> clean
[{'order_id': 1, 'amount': 60800, 'status': 'DELIVERED'}, {'order_id': 4, 'amount': 7000, 'status': 'CANCELLED'}]
>>> rejected
['2', '3']
```
This clean/reject pattern is the heart of every ingestion pipeline. You'll build a proper version in [18-mini-project-etl.md](18-mini-project-etl.md).

---

## In PySpark
- You **don't loop over rows** in Spark (that defeats distributed processing). Instead, you write column expressions: `F.when(cond, a).otherwise(b)` is Spark's `if/else`, and `filter()` is its `if` filter.
- Comprehensions are still used constantly to **build expressions**:
  ```python
  df.select([F.col(c).alias(c.lower()) for c in df.columns])            # rename all columns
  df.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in df.columns])   # null count per column
  ```

## Common mistakes
1. Wrong indentation (mixing tabs and spaces)
2. Modifying a list while looping over it. Loop over a copy, or build a new list.
3. `range(len(x))` with indexing instead of `enumerate` / direct iteration
4. Putting `if/else` after the `for` in a comprehension (only a filter-`if` goes there)
5. Huge list comprehensions on big files (use generators)
6. Infinite `while` loops (forgetting to update the condition)

## Interview questions
1. List comprehension vs generator expression?
2. What does `for … else` do?
3. How do `break` and `continue` differ?
4. How do you iterate over two lists at the same time? What if their lengths differ?
5. Flatten `[[1, 2], [3], [4, 5]]` in one line.

## Try it yourself (answers in [20-solutions.md](20-solutions.md#03-control-flow-and-comprehensions))
1. Print FizzBuzz for 1–15 (multiples of 3 → "Fizz", of 5 → "Buzz", of both → "FizzBuzz").
2. From `amounts = [60800, 800, 12000, 7000, 19000, 60800, 7000, 12800]`, build a list of the unique amounts above 10,000, sorted descending.
3. Given `header = ["order_id", "amount"]` and `rows = [["1", "60800"], ["2", "800"]]`, build a list of dicts.
4. Count the vowels in "data engineering" with a generator expression.
5. Write a `while` loop that doubles a wait time starting at 1 second until it exceeds 30, printing each value (exponential backoff).

**Next:** [04-data-structures.md](04-data-structures.md)
