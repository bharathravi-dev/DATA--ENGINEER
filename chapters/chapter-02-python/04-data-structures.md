# 04: Data Structures ⭐

> The most tested Python topic in data engineering interviews: "group these records", "count these words", "merge these dicts", "find the duplicates". Master lists and dicts and you can solve most of them.

## What you'll learn
- `list`, `tuple`, `set`, `dict`: what each is for, with their key operations
- Sorting with `sorted()` and `key=`
- Nested structures (lists of dicts = JSON records)
- Shallow vs deep copy
- The `collections` module: `Counter`, `defaultdict`, `deque`, `namedtuple`, `OrderedDict`
- Time complexity: why `x in set` is fast and `x in list` is slow

---

## 1. Choosing the right structure

| Structure | Syntax | Ordered | Mutable | Duplicates | Lookup by | Use for |
|---|---|---|---|---|---|---|
| **list** | `[1, 2, 2]` | ✅ | ✅ | ✅ | index | Sequences of records, rows |
| **tuple** | `(1, 2)` | ✅ | ❌ | ✅ | index | Fixed records, dict keys, returning several values |
| **set** | `{1, 2}` | ❌ | ✅ | ❌ | membership | Unique values, dedup, fast "seen?" checks |
| **dict** | `{"id": 1}` | ✅ (insertion order) | ✅ | Keys unique | key | Records, lookups, grouping, JSON |

**Analogy:**
- **list**: a queue of people (order matters, and the same person can stand twice)
- **tuple**: a sealed envelope (fixed contents)
- **set**: a guest list (each name once; you only ask "is X on it?")
- **dict**: a phone book (look up a number by name)

---

## 2. Lists

```python
>>> orders = [60800, 800, 12000]
>>> orders.append(7000)            # add to the end
>>> orders.extend([19000, 60800])  # add many
>>> orders.insert(0, 100)          # insert at a position (slow on big lists)
>>> orders
[100, 60800, 800, 12000, 7000, 19000, 60800]
>>> orders.remove(100)             # remove the first matching VALUE
>>> last = orders.pop()            # remove and return the last element
>>> last, orders
(60800, [60800, 800, 12000, 7000, 19000])
>>> len(orders), sum(orders), max(orders), min(orders)
(5, 99600, 60800, 800)
>>> orders.index(12000), orders.count(800)
(2, 1)
>>> 7000 in orders
True
```

### Slicing `[start:stop:step]`
```python
>>> nums = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
>>> nums[2:5], nums[:3], nums[-3:]
([2, 3, 4], [0, 1, 2], [7, 8, 9])
>>> nums[::2], nums[::-1]                 # every 2nd element; reversed
([0, 2, 4, 6, 8], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0])
```
**Batching** (e.g. sending 1,000 records per API call):
```python
>>> ids = list(range(1, 11))
>>> [ids[i:i + 4] for i in range(0, len(ids), 4)]
[[1, 2, 3, 4], [5, 6, 7, 8], [9, 10]]
```

### Sorting
```python
>>> amounts = [12000, 800, 60800, 7000]
>>> sorted(amounts)                    # returns a NEW list
[800, 7000, 12000, 60800]
>>> sorted(amounts, reverse=True)
[60800, 12000, 7000, 800]
>>> amounts.sort()                     # sorts IN PLACE and returns None
>>> amounts
[800, 7000, 12000, 60800]
```
⚠️ `x = amounts.sort()` makes `x` None, a classic bug.

**Sort records with `key=`** (like SQL `ORDER BY`):
```python
>>> emps = [
...     {"name": "Asha", "dept": 1, "salary": 150000},
...     {"name": "Ravi", "dept": 1, "salary": 120000},
...     {"name": "Priya", "dept": 2, "salary": 110000},
...     {"name": "Meena", "dept": 1, "salary": 120000},
... ]
>>> [e["name"] for e in sorted(emps, key=lambda e: e["salary"], reverse=True)]
['Asha', 'Ravi', 'Meena', 'Priya']
>>> # ORDER BY dept ASC, salary DESC, name ASC  → use a tuple key; negate the number for DESC
>>> [e["name"] for e in sorted(emps, key=lambda e: (e["dept"], -e["salary"], e["name"]))]
['Asha', 'Meena', 'Ravi', 'Priya']
```
Python's sort is **stable**: rows that compare equal keep their original order. (Ravi came before Meena in the first sort for that reason.)

---

## 3. Tuples

```python
>>> point = (12.97, 77.59)
>>> lat, lon = point                 # unpacking
>>> lat
12.97
>>> single = (5,)                    # a one-element tuple needs a trailing comma
>>> first, *rest = [1, 2, 3, 4]      # star unpacking
>>> first, rest
(1, [2, 3, 4])
```
Tuples are **hashable** (when their contents are), so they can be **dict keys** or set members. Lists can't:
```python
>>> sales = {("2026-01", "Electronics"): 61600, ("2026-02", "Furniture"): 31000}
>>> sales[("2026-01", "Electronics")]
61600
```

---

## 4. Sets

```python
>>> statuses = {"DELIVERED", "SHIPPED", "DELIVERED"}
>>> len(statuses)                          # duplicates removed automatically
2
>>> jan = {"u1", "u2", "u3"}
>>> feb = {"u2", "u3", "u4"}
>>> sorted(jan & feb)       # intersection: active in both months (retention!)
['u2', 'u3']
>>> sorted(jan | feb)       # union: everyone
['u1', 'u2', 'u3', 'u4']
>>> sorted(jan - feb)       # difference: churned users
['u1']
>>> sorted(jan ^ feb)       # symmetric difference: in exactly one month
['u1', 'u4']
>>> {"u1"} <= jan           # subset
True
>>> empty = set()           # NOT {}  ({} is an empty dict!)
```
**Order-preserving dedup** (sets lose order; dicts keep it):
```python
>>> ids = [3, 1, 3, 2, 1]
>>> list(dict.fromkeys(ids))
[3, 1, 2]
```
**Data engineering use:** comparing the columns of two schemas:
```python
>>> source_cols = {"order_id", "amount", "status", "channel"}
>>> target_cols = {"order_id", "amount", "status"}
>>> source_cols - target_cols        # new columns that appeared in the source (schema drift!)
{'channel'}
```

---

## 5. ⭐ Dictionaries

```python
>>> emp = {"name": "Asha", "dept": 1, "salary": 150000}
>>> emp["name"]
'Asha'
>>> emp["email"]                          # missing key → KeyError
Traceback (most recent call last):
  ...
KeyError: 'email'
>>> emp.get("email")                      # returns None instead of raising
>>> emp.get("email", "n/a")               # with a default
'n/a'
>>> emp["email"] = "asha@co.com"          # add or update
>>> emp.update({"salary": 155000, "city": "Bangalore"})
>>> emp.pop("city")                       # remove and return
'Bangalore'
>>> "salary" in emp                       # checks KEYS
True
>>> list(emp.keys())
['name', 'dept', 'salary', 'email']
>>> list(emp.values())
['Asha', 1, 155000, 'asha@co.com']
```

### Merging dicts
```python
>>> defaults = {"retries": 3, "timeout": 30, "env": "dev"}
>>> overrides = {"env": "prod"}
>>> {**defaults, **overrides}          # the later dict wins
{'retries': 3, 'timeout': 30, 'env': 'prod'}
>>> defaults | overrides               # 3.9+ operator
{'retries': 3, 'timeout': 30, 'env': 'prod'}
```
That's exactly how config layering works (defaults ← config file ← environment variables).

### setdefault and lookups
```python
>>> dept_names = {1: "Engineering", 2: "Sales", 3: "HR"}
>>> emps = [("Asha", 1), ("Priya", 2), ("Lakshmi", None)]
>>> [(n, dept_names.get(d, "Unassigned")) for n, d in emps]     # a dict as a lookup table = a join
[('Asha', 'Engineering'), ('Priya', 'Sales'), ('Lakshmi', 'Unassigned')]
```
Looking things up in a dict is like a **broadcast join** in Spark: a small lookup table in memory, probed for each record.

### ⭐ Grouping records (GROUP BY in plain Python)
```python
>>> orders = [
...     {"customer": 1, "amount": 60800}, {"customer": 2, "amount": 800},
...     {"customer": 1, "amount": 12000}, {"customer": 3, "amount": 12800},
...     {"customer": 1, "amount": 7000},  {"customer": 2, "amount": 19000},
... ]
>>> totals = {}
>>> for o in orders:
...     totals[o["customer"]] = totals.get(o["customer"], 0) + o["amount"]
...
>>> totals
{1: 79800, 2: 19800, 3: 12800}
>>> max(totals, key=totals.get)            # the key with the highest value
1
>>> sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
[(1, 79800), (2, 19800), (3, 12800)]
```

### Inverting a dict
```python
>>> code_to_city = {"BLR": "Bangalore", "BOM": "Mumbai"}
>>> {v: k for k, v in code_to_city.items()}
{'Bangalore': 'BLR', 'Mumbai': 'BOM'}
```

---

## 6. Nested structures: working with JSON-like data

API responses and JSON files are **lists of dicts with nested dicts and lists**:
```python
>>> customer = {
...     "customer_id": 1, "name": "Anil",
...     "address": {"city": "Bangalore", "pincode": "560001"},
...     "tags": ["premium"],
... }
>>> customer["address"]["city"]
'Bangalore'
>>> customer["tags"][0]
'premium'
>>> customer.get("address", {}).get("country", "IN")     # safe navigation through missing keys
'IN'
```
**Flattening a nested record** (a common interview task, and what Spark's `select("address.city")` does):
```python
>>> def flatten(d, parent_key="", sep="_"):
...     out = {}
...     for k, v in d.items():
...         key = f"{parent_key}{sep}{k}" if parent_key else k
...         if isinstance(v, dict):
...             out.update(flatten(v, key, sep))
...         else:
...             out[key] = v
...     return out
...
>>> flatten(customer)
{'customer_id': 1, 'name': 'Anil', 'address_city': 'Bangalore', 'address_pincode': '560001', 'tags': ['premium']}
```

---

## 7. Shallow vs deep copy ⚠️

```python
>>> import copy
>>> original = {"name": "Anil", "tags": ["premium"]}
>>> shallow = original.copy()            # a new outer dict, but the SAME inner list
>>> shallow["tags"].append("vip")
>>> original["tags"]                     # the original changed too!
['premium', 'vip']
>>> deep = copy.deepcopy(original)       # copies everything, recursively
>>> deep["tags"].append("new")
>>> original["tags"]
['premium', 'vip']
```
| Copy | How | Inner objects |
|---|---|---|
| Assignment `b = a` | — | Same object entirely |
| Shallow | `a.copy()`, `list(a)`, `a[:]`, `{**a}` | Shared |
| Deep | `copy.deepcopy(a)` | Independent |

---

## 8. The collections module

### Counter: counting made easy
```python
>>> from collections import Counter
>>> statuses = ["DELIVERED", "DELIVERED", "SHIPPED", "CANCELLED", "DELIVERED"]
>>> c = Counter(statuses)
>>> c
Counter({'DELIVERED': 3, 'SHIPPED': 1, 'CANCELLED': 1})
>>> c.most_common(1)
[('DELIVERED', 3)]
>>> c["PENDING"]                                  # a missing key gives 0, not an error
0
>>> Counter("data engineering").most_common(3)
[('e', 3), ('n', 3), ('a', 2)]
>>> [k for k, v in Counter([1, 2, 2, 3, 3, 3]).items() if v > 1]   # find duplicates
[2, 3]
```

### defaultdict: auto-create missing values
```python
>>> from collections import defaultdict
>>> by_dept = defaultdict(list)                   # missing key → a new empty list
>>> for name, dept in [("Asha", 1), ("Ravi", 1), ("Priya", 2)]:
...     by_dept[dept].append(name)
...
>>> dict(by_dept)
{1: ['Asha', 'Ravi'], 2: ['Priya']}
>>> totals = defaultdict(int)                     # missing key → 0
>>> for cust, amt in [(1, 60800), (2, 800), (1, 12000)]:
...     totals[cust] += amt
...
>>> dict(totals)
{1: 72800, 2: 800}
```

### deque: fast appends and pops at both ends
```python
>>> from collections import deque
>>> recent = deque(maxlen=3)            # keeps only the last 3 items (sliding window, tail of a log)
>>> for event in ["e1", "e2", "e3", "e4"]:
...     recent.append(event)
...
>>> list(recent)
['e2', 'e3', 'e4']
>>> q = deque(["task1", "task2"])
>>> q.popleft()                         # O(1); list.pop(0) is O(n)
'task1'
```

### namedtuple: lightweight records
```python
>>> from collections import namedtuple
>>> Order = namedtuple("Order", ["order_id", "amount", "status"])
>>> o = Order(1, 60800, "DELIVERED")
>>> o.amount, o[2]
(60800, 'DELIVERED')
>>> o._asdict()
{'order_id': 1, 'amount': 60800, 'status': 'DELIVERED'}
```
(For richer records with defaults and type hints, use **dataclasses**: file 09.)

---

## 9. Time complexity (Big-O): why your choice matters

| Operation | list | set / dict |
|---|---|---|
| `x in collection` | **O(n)**: scans every element | **O(1)**: a hash lookup |
| Get by index / key | O(1) | O(1) |
| Append / add | O(1) | O(1) |
| Insert / delete at the front | O(n) | — |

```python
# ❌ O(n × m): for 1M orders × 100k valid ids = 100 billion comparisons
valid_ids = [ ... 100_000 ids ... ]
good = [o for o in orders if o["customer_id"] in valid_ids]

# ✅ O(n): convert to a set once
valid_ids = set(valid_ids)
good = [o for o in orders if o["customer_id"] in valid_ids]
```
That one-line change can turn a 2-hour script into a 2-second one. It comes up in interviews and in real code reviews.

---

## In PySpark
| Python | PySpark equivalent |
|---|---|
| Grouping with a dict / defaultdict | `df.groupBy("customer").agg(F.sum("amount"))` |
| Dict lookup (`dept_names.get(d)`) | Join with a small table (broadcast join), or `F.create_map` |
| `Counter` | `df.groupBy("status").count()` |
| Set difference of columns | `set(df1.columns) - set(df2.columns)` (literally the same!) |
| Flatten a nested dict | `df.select("address.*")` |
| A list of dicts | `spark.createDataFrame(list_of_dicts)` |
| `sorted(key=…)` | `df.orderBy(F.col("salary").desc())` |

## Common mistakes
1. `x = mylist.sort()` (it returns None)
2. Using `{}` for an empty set
3. `KeyError` from `d[key]` on optional fields (use `.get`)
4. Shallow-copying nested data and then modifying it
5. `in` checks against a big list inside a loop (use a set)
6. Modifying a dict while iterating over it (`RuntimeError: dictionary changed size during iteration`)
7. Using a list as a dict key (`TypeError: unhashable type: 'list'`); use a tuple

## Interview questions
1. List vs tuple vs set vs dict?
2. Why can a tuple be a dict key but a list can't?
3. How do you remove duplicates from a list while preserving order?
4. How do you find the most frequent element?
5. How do you merge two dicts? What if keys overlap?
6. Shallow vs deep copy?
7. What's the time complexity of `in` for a list vs a set?
8. How would you group a list of records by a key?
9. How do you sort a list of dicts by two keys, one descending?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#04-data-structures))
1. From `words = "the quick brown fox jumps over the lazy dog the end".split()`, find the 2 most common words.
2. Group these by department into `{dept: [names]}`: `[("Asha",1),("Ravi",1),("Priya",2),("Suresh",3),("Meena",1)]`.
3. Given two lists of customer ids, `[1,2,3,4]` (January) and `[2,4,5]` (February), find the retained, churned and new customers.
4. Find the second-highest **distinct** salary in `[150000, 120000, 120000, 110000, 90000]` without sorting the whole list twice.
5. Write `deep_get(d, "address.city", default=None)` that safely follows a dotted path through nested dicts.
6. Given the `orders` list from section 5, build `{customer: {"orders": n, "total": sum, "max": max}}`.

**Next:** [05-functions.md](05-functions.md)
