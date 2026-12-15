# 02: Basics: Variables, Types & Operators

## What you'll learn
- Variables and naming rules
- The core types: `int`, `float`, `str`, `bool`, `None`
- Dynamic typing and `type()` / `isinstance()`
- Type conversion (casting), and why `int("12a")` fails
- Arithmetic, comparison, logical and membership operators
- f-strings for formatting output
- Mutable vs immutable objects, and `is` vs `==`
- Truthiness (what counts as True/False)

---

## 1. Variables

A **variable** is a **name that points to a value**. Think of it as a label on a box, not the box itself.
```python
>>> amount = 60800
>>> status = "DELIVERED"
>>> amount
60800
>>> amount = amount + 100     # re-point the label to a new value
>>> amount
60900
```

**Naming rules and conventions (PEP 8, Python's style guide):**
| Rule | Example |
|---|---|
| Letters, digits, underscore; can't start with a digit | `order_2026` ✅ `2026_order` ❌ |
| Case-sensitive | `Amount` ≠ `amount` |
| Variables and functions use `snake_case` | `customer_id`, `load_orders()` |
| Constants use `UPPER_CASE` | `MAX_RETRIES = 3` |
| Classes use `PascalCase` | `OrderValidator` |
| Don't shadow built-ins | ❌ `list = [1, 2]`, ❌ `id = 5`, ❌ `type = "x"` |

Multiple assignment and swapping:
```python
>>> a, b = 1, 2
>>> a, b = b, a          # swap without a temp variable
>>> a, b
(2, 1)
```

---

## 2. Core data types

| Type | Example | Notes |
|---|---|---|
| `int` | `42`, `-7`, `1_000_000` | Unlimited size; underscores are only for readability |
| `float` | `3.14`, `1e6` | 64-bit floating point (approximate!) |
| `str` | `"Asha"`, `'Pune'` | Text; immutable |
| `bool` | `True`, `False` | A subclass of int (`True == 1`) |
| `NoneType` | `None` | "No value", like SQL NULL |

```python
>>> type(42), type(3.14), type("hi"), type(True), type(None)
(<class 'int'>, <class 'float'>, <class 'str'>, <class 'bool'>, <class 'NoneType'>)
>>> isinstance(42, int)            # preferred over type(x) == int
True
>>> isinstance(True, int)          # surprise: bool IS an int
True
```

### Dynamic typing
Python checks types **at runtime**, not when you write the code. A variable can point to any type:
```python
>>> x = 10
>>> x = "ten"        # allowed: x now points to a str
```
That's flexible, but it means bugs show up only when the line runs. That's why we add **type hints** (file 05) and tests (file 16).

### ⚠️ Floats are approximate
```python
>>> 0.1 + 0.2
0.30000000000000004
>>> 0.1 + 0.2 == 0.3
False
>>> round(0.1 + 0.2, 2) == 0.3
True
>>> from decimal import Decimal
>>> Decimal("0.1") + Decimal("0.2")          # exact decimal arithmetic: use it for money
Decimal('0.3')
```
**Data engineering note:** this is the same reason you use `DECIMAL` (not `FLOAT`) for money columns in SQL and Spark (Chapter 1).

---

## 3. Type conversion (casting)

```python
>>> int("42")
42
>>> float("19.5")
19.5
>>> str(60800)
'60800'
>>> int(19.99)                 # truncates toward zero; it doesn't round
19
>>> round(19.99)
20
>>> bool(""), bool("0"), bool(0)
(False, True, False)
>>> int(" 42 ")                # surrounding spaces are OK
42
```
Bad input raises `ValueError`:
```python
>>> int("12a")
Traceback (most recent call last):
  ...
ValueError: invalid literal for int() with base 10: '12a'
>>> int("19.5")                # int() won't parse a decimal string
Traceback (most recent call last):
  ...
ValueError: invalid literal for int() with base 10: '19.5'
>>> int(float("19.5"))
19
```
**This is exactly what happens with dirty source data** (`orders.csv` has an amount of `12a`). File 08 shows how to catch these errors and quarantine the bad rows instead of crashing.

---

## 4. Operators

### Arithmetic
```python
>>> 7 + 2, 7 - 2, 7 * 2
(9, 5, 14)
>>> 7 / 2          # true division ALWAYS returns a float
3.5
>>> 7 // 2         # floor division
3
>>> 7 % 2          # modulo (remainder): handy for "every Nth row", even/odd
1
>>> 2 ** 10        # power
1024
>>> -7 // 2        # floors toward negative infinity
-4
```
> Unlike PostgreSQL / SQL Server, `/` in Python never does integer division: `5 / 2 == 2.5`.

### Comparison, logical, membership
```python
>>> 5 > 3, 5 == 5.0, "a" < "b"
(True, True, True)
>>> amount = 60800
>>> 10000 <= amount <= 100000        # chained comparison
True
>>> status = "SHIPPED"
>>> status == "DELIVERED" or status == "SHIPPED"
True
>>> status in ("DELIVERED", "SHIPPED")        # membership: cleaner
True
>>> not True
False
>>> "Pune" in "Pune, Maharashtra"             # substring check
True
```
`and` / `or` **short-circuit**: `x is not None and x > 0` never evaluates `x > 0` when `x` is None. That avoids an error.

### Augmented assignment
```python
>>> total = 0
>>> total += 60800
>>> total -= 800
>>> total
60000
```
Python has no `++` / `--`.

---

## 5. Strings: the basics (file 06 goes deeper)

```python
>>> name = "Asha"
>>> len(name)
4
>>> name[0], name[-1]          # indexing: 0-based; negative counts from the end
('A', 'a')
>>> name[1:3]                  # slicing [start:stop): the stop index is excluded
'sh'
>>> name.upper(), name.lower()
('ASHA', 'asha')
>>> "  DELIVERED ".strip()
'DELIVERED'
>>> "a,b,c".split(",")
['a', 'b', 'c']
>>> "-".join(["2026", "03", "01"])
'2026-03-01'
>>> "DELIVERED".startswith("DEL")
True
>>> name + " Kumar"            # concatenation
'Asha Kumar'
>>> "ab" * 3
'ababab'
```
Strings are **immutable**: `name[0] = "B"` raises a `TypeError`. Methods return **new** strings.

### f-strings (formatted strings)
```python
>>> emp, salary = "Asha", 150000
>>> f"{emp} earns {salary}"
'Asha earns 150000'
>>> f"{salary:,}"                         # thousands separator
'150,000'
>>> f"{97777.7777:.2f}"                   # 2 decimal places
'97777.78'
>>> f"{0.125:.1%}"                        # percentage
'12.5%'
>>> f"|{emp:<8}|{emp:>8}|{emp:^8}|"       # align left / right / centre in 8 characters
'|Asha    |    Asha|  Asha  |'
>>> f"{7:03d}"                            # zero-pad
'007'
>>> f"{salary=}"                          # debugging shortcut (3.8+)
'salary=150000'
```

---

## 6. None: Python's "no value"

```python
>>> email = None
>>> email is None              # always compare None with `is`, not ==
True
>>> result = print("hi")       # functions with no return statement return None
hi
>>> result is None
True
```
| SQL | Python |
|---|---|
| `NULL` | `None` |
| `col IS NULL` | `x is None` |
| `COALESCE(email, 'n/a')` | `email if email is not None else "n/a"` (or `email or "n/a"`, see the caveat below) |

---

## 7. Truthiness

In `if` and `while`, Python treats these as **False**: `False`, `None`, `0`, `0.0`, `""`, `[]`, `{}`, `set()`, `()`. Everything else is True.
```python
>>> bool([]), bool([0]), bool(""), bool(" "), bool(0), bool(None)
(False, True, False, True, False, False)
>>> rows = []
>>> "no data" if not rows else "has data"
'no data'
```
⚠️ **The `or` default trap:**
```python
>>> discount = 0
>>> discount or 10             # 0 is falsy → you get 10, probably a bug!
10
>>> discount if discount is not None else 10
0
```

---

## 8. Mutable vs immutable, and `is` vs `==`

| Immutable (can't change in place) | Mutable (can change in place) |
|---|---|
| `int`, `float`, `str`, `bool`, `tuple`, `frozenset`, `None` | `list`, `dict`, `set`, most objects |

```python
>>> a = [1, 2, 3]
>>> b = a              # b is the SAME list (two labels on one box)
>>> b.append(4)
>>> a
[1, 2, 3, 4]
>>> c = a.copy()       # a new list
>>> c.append(5)
>>> a
[1, 2, 3, 4]
>>> a == c[:4], a is c     # == compares values; `is` checks for the same object
(True, False)
```
This "shared reference" behaviour causes real bugs (the mutable default argument trap in file 05, nested copies in file 04).

---

## In PySpark
- A PySpark `Column` uses operators too, but they mean **expressions**: `F.col("amount") > 10000`.
- In PySpark, use `&`, `|`, `~` (not `and` / `or` / `not`) and **parentheses**: `(F.col("a") > 1) & (F.col("b") == "X")`. Using `and` raises an error.
- `None` becomes `null` in Spark DataFrames.

## Common mistakes
1. `"5" + 5` → `TypeError`. Convert first: `int("5") + 5`.
2. Comparing floats with `==`
3. `x == None` instead of `x is None`
4. `value or default` when 0 or `""` is a valid value
5. Naming variables `list`, `dict`, `str`, `id`, `type` (shadows built-ins)
6. Assuming `b = a` copies a list

## Interview questions
1. Mutable vs immutable types, with examples?
2. `is` vs `==`?
3. What does `7 // 2` return? `-7 // 2`?
4. Why is `0.1 + 0.2 != 0.3`? How do you handle money?
5. What values are falsy in Python?
6. What is dynamic typing?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#02-basics-variables-types-operators))
1. Given `amount_str = " 60,800 "`, convert it to the integer 60800.
2. Print `Order 7 | ₹7,000.00 | SHIPPED` using an f-string from `order_id = 7`, `amount = 7000`, `status = "shipped"`.
3. Using `%`, print whether each number from 1 to 10 is even or odd.
4. What's the output of `bool("False")`, and why?
5. Write an expression that is True when `amount` is between 10,000 and 50,000 and `status` is "DELIVERED" or "SHIPPED".

**Next:** [03-control-flow-and-comprehensions.md](03-control-flow-and-comprehensions.md)
