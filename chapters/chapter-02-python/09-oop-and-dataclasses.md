# 09: Object-Oriented Programming & Dataclasses

## What you'll learn
- Classes and objects: why and when to use them in data engineering
- `__init__`, instance vs class attributes, methods
- Dunder (magic) methods: `__repr__`, `__str__`, `__eq__`, `__len__`, `__lt__`
- Properties, `@classmethod` and `@staticmethod`
- Inheritance, `super()`, polymorphism, and abstract base classes
- Composition over inheritance
- ⭐ `@dataclass`: the practical way to model records and configs
- Validating data with dataclasses (and a note on pydantic)

---

## 1. Why classes?

So far we've used dicts for records and functions for logic. A **class** bundles **data (attributes)** and **behaviour (methods)** into one type.

**Analogy:** a class is a **blueprint** ("an order has an id, an amount and a status, and can be cancelled"). An **object** (instance) is one actual order built from that blueprint.

**When classes help in data engineering:**
- **Connectors / clients:** `S3Client`, `ApiClient` (they hold config, a session and credentials, plus methods like `get_page()`)
- **Pipeline steps** with a common interface: `Extractor.extract()`, `Loader.load()`
- **Typed records and configs:** `Order`, `PipelineConfig` (dataclasses)
- Reading framework code: Airflow operators, Spark classes and test fixtures are all classes

**When not to use them:** for a simple transformation, a function is clearer. Don't create classes just to wrap one function.

---

## 2. Defining a class

```python
>>> class Order:
...     currency = "INR"                          # class attribute: shared by all instances
...
...     def __init__(self, order_id, amount, status="PENDING"):   # constructor: runs on creation
...         self.order_id = order_id              # instance attributes: unique to each object
...         self.amount = amount
...         self.status = status
...
...     def cancel(self):                         # method: `self` is the object itself
...         self.status = "CANCELLED"
...
...     def with_tax(self, rate=0.18):
...         return round(self.amount * (1 + rate), 2)
...
>>> o = Order(1, 60800, "DELIVERED")             # create an instance
>>> o.amount, o.status, o.currency
(60800, 'DELIVERED', 'INR')
>>> o.with_tax()
71744.0
>>> o2 = Order(7, 7000)
>>> o2.cancel()
>>> o2.status
'CANCELLED'
>>> o                                            # the default repr isn't helpful…
<__main__.Order object at 0x...>
```
(`0x...` stands for a memory address that's different every time.)

---

## 3. Dunder (magic) methods

Methods named `__like_this__` hook into Python's built-in behaviour:
```python
>>> class Order:
...     def __init__(self, order_id, amount, status="PENDING"):
...         self.order_id, self.amount, self.status = order_id, amount, status
...     def __repr__(self):                       # developer view: shown in the REPL, logs and debuggers
...         return f"Order(order_id={self.order_id}, amount={self.amount}, status={self.status!r})"
...     def __str__(self):                        # user view: print() and str()
...         return f"Order #{self.order_id}: ₹{self.amount:,} ({self.status})"
...     def __eq__(self, other):                  # ==
...         return isinstance(other, Order) and self.order_id == other.order_id
...     def __lt__(self, other):                  # <  (lets sorted() work)
...         return self.amount < other.amount
...     def __hash__(self):                       # so it can go in sets and be a dict key
...         return hash(self.order_id)
...
>>> o = Order(1, 60800, "DELIVERED")
>>> o
Order(order_id=1, amount=60800, status='DELIVERED')
>>> print(o)
Order #1: ₹60,800 (DELIVERED)
>>> Order(1, 999) == o                            # equal by order_id
True
>>> sorted([Order(2, 800), o, Order(3, 12000)])
[Order(order_id=2, amount=800, status='PENDING'), Order(order_id=3, amount=12000, status='PENDING'), Order(order_id=1, amount=60800, status='DELIVERED')]
>>> len({Order(1, 1), Order(1, 2), Order(2, 3)})  # deduplicated via __hash__/__eq__
2
```
Others: `__len__` (`len(obj)`), `__iter__` (`for x in obj`), `__getitem__` (`obj[i]`), `__contains__` (`in`), `__enter__`/`__exit__` (`with`, file 10), `__call__` (`obj()`).

---

## 4. Properties, classmethods, staticmethods

```python
>>> class Batch:
...     def __init__(self, rows):
...         self._rows = list(rows)              # leading underscore = "internal, please don't touch"
...
...     @property                                # computed attribute: accessed like a field
...     def size(self):
...         return len(self._rows)
...
...     @classmethod                             # alternative constructor: receives the class
...     def from_csv_line(cls, line):
...         return cls(line.split(","))
...
...     @staticmethod                            # just a function grouped in the class: no self or cls
...     def is_valid_amount(value):
...         return value.isdigit()
...
>>> b = Batch.from_csv_line("60800,800,12a")
>>> b.size
3
>>> [v for v in b._rows if Batch.is_valid_amount(v)]
['60800', '800']
```
You'll often see `@classmethod` constructors like `Config.from_file(path)`, `Config.from_env()` and `pd.DataFrame.from_dict(...)`.

---

## 5. Inheritance & polymorphism

**Inheritance:** a child class reuses and extends a parent class. **Polymorphism:** different classes share the same method name, so calling code doesn't care which one it has.
```python
>>> from abc import ABC, abstractmethod
>>> class Extractor(ABC):                       # abstract base class: a contract
...     def __init__(self, source):
...         self.source = source
...     @abstractmethod
...     def extract(self):                       # every subclass MUST implement this
...         ...
...     def describe(self):                      # shared, inherited behaviour
...         return f"{type(self).__name__} reading {self.source}"
...
>>> class CsvExtractor(Extractor):
...     def extract(self):
...         import csv
...         with open(self.source, newline="", encoding="utf-8") as f:
...             return list(csv.DictReader(f))
...
>>> class JsonExtractor(Extractor):
...     def extract(self):
...         import json
...         with open(self.source, encoding="utf-8") as f:
...             return json.load(f)
...
>>> extractors = [CsvExtractor("practice-data/products.csv"), JsonExtractor("practice-data/customers.json")]
>>> for ex in extractors:                         # polymorphism: same call, different behaviour
...     print(ex.describe(), "->", len(ex.extract()), "records")
...
CsvExtractor reading practice-data/products.csv -> 4 records
JsonExtractor reading practice-data/customers.json -> 5 records
>>> Extractor("x")                                # an abstract class can't be instantiated
Traceback (most recent call last):
  ...
TypeError: Can't instantiate abstract class Extractor without an implementation for abstract method 'extract'
```
### super(): extend the parent instead of replacing it
```python
>>> class ApiExtractor(Extractor):
...     def __init__(self, source, token_env="API_TOKEN"):
...         super().__init__(source)              # run the parent's __init__ (sets self.source)
...         self.token_env = token_env
...     def extract(self):
...         return []                             # (file 13 implements a real one)
...
>>> ApiExtractor("https://api.example.com/orders").describe()
'ApiExtractor reading https://api.example.com/orders'
```

### Composition over inheritance
Deep inheritance trees get hard to follow. Often it's better for an object to **have** other objects:
```python
class Pipeline:
    def __init__(self, extractor: Extractor, transformers: list, loader):
        self.extractor, self.transformers, self.loader = extractor, transformers, loader

    def run(self):
        rows = self.extractor.extract()
        for t in self.transformers:
            rows = t(rows)
        return self.loader.load(rows)

# Swap parts without changing Pipeline: a CSV source today, an API tomorrow, a fake loader in tests
```

---

## 6. ⭐ Dataclasses: classes for data, without the boilerplate

`@dataclass` auto-generates `__init__`, `__repr__` and `__eq__` from type-annotated fields:
```python
>>> from dataclasses import dataclass, field, asdict, replace
>>> @dataclass
... class Order:
...     order_id: int
...     customer_id: int
...     amount: int
...     status: str = "PENDING"                      # default value
...     tags: list[str] = field(default_factory=list) # mutable default → default_factory (never [] directly)
...
>>> o = Order(1, 1, 60800, "DELIVERED")
>>> o
Order(order_id=1, customer_id=1, amount=60800, status='DELIVERED', tags=[])
>>> o == Order(1, 1, 60800, "DELIVERED")
True
>>> asdict(o)                                        # → dict (ready for json.dumps or a DataFrame)
{'order_id': 1, 'customer_id': 1, 'amount': 60800, 'status': 'DELIVERED', 'tags': []}
>>> replace(o, status="SHIPPED")                     # copy with changes
Order(order_id=1, customer_id=1, amount=60800, status='SHIPPED', tags=[])
```

### Validation in `__post_init__`
```python
>>> VALID_STATUSES = {"DELIVERED", "SHIPPED", "CANCELLED", "PENDING"}
>>> @dataclass(frozen=True)                          # frozen = immutable (and hashable)
... class CleanOrder:
...     order_id: int
...     amount: int
...     status: str
...     def __post_init__(self):
...         if self.amount < 0:
...             raise ValueError(f"order {self.order_id}: negative amount")
...         if self.status not in VALID_STATUSES:
...             raise ValueError(f"order {self.order_id}: bad status {self.status!r}")
...
...     @classmethod
...     def from_raw(cls, row: dict) -> "CleanOrder":
...         return cls(int(row["order_id"]), int(row["amount"]), row["status"].strip().upper())
...
>>> CleanOrder.from_raw({"order_id": "2", "amount": "800", "status": " delivered"})
CleanOrder(order_id=2, amount=800, status='DELIVERED')
>>> CleanOrder.from_raw({"order_id": "3", "amount": "100", "status": "LOST"})
Traceback (most recent call last):
  ...
ValueError: order 3: bad status 'LOST'
>>> c = CleanOrder(1, 10, "PENDING")
>>> c.amount = 20
Traceback (most recent call last):
  ...
dataclasses.FrozenInstanceError: cannot assign to field 'amount'
```

### A config dataclass (used in the mini project)
```python
from dataclasses import dataclass
import json, os

@dataclass(frozen=True)
class PipelineConfig:
    input_path: str
    db_path: str
    reject_threshold: float = 0.25
    log_level: str = "INFO"

    @classmethod
    def from_file(cls, path: str) -> "PipelineConfig":
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["log_level"] = os.environ.get("LOG_LEVEL", data.get("log_level", "INFO"))   # env var override
        return cls(**data)          # unknown keys raise a TypeError: typos are caught early
```

### Dataclass vs dict vs namedtuple vs pydantic
| | dict | namedtuple | dataclass | pydantic `BaseModel` |
|---|---|---|---|---|
| Field names checked | ❌ | ✅ | ✅ | ✅ |
| Defaults | — | ✅ | ✅ | ✅ |
| Mutable | ✅ | ❌ | ✅ (or frozen) | ✅ |
| Type conversion and validation | ❌ | ❌ | Manual (`__post_init__`) | ✅ Automatic (`"42"` → 42, with clear errors) |
| Standard library | ✅ | ✅ | ✅ | ❌ (pip install pydantic) |
| Best for | Raw JSON | Tiny immutable records | Internal records, configs | API payloads, config validation (used by FastAPI) |

---

## In PySpark
- You use classes constantly: `SparkSession.builder...getOrCreate()` (the builder pattern), `DataFrame`, `Column`, `Window`.
- `Row` objects behave like namedtuples: `row.amount`, `row["amount"]`, `row.asDict()`.
- `spark.createDataFrame([asdict(o) for o in orders])` turns dataclasses into a DataFrame.
- Spark **schemas** (`StructType([StructField("amount", IntegerType())])`) are the DataFrame equivalent of typed dataclass fields.

## Common mistakes
1. Forgetting `self` as the first method parameter
2. Mutable class attributes shared by every instance (`tags = []` at class level)
3. `tags: list = []` in a dataclass (error). Use `field(default_factory=list)`.
4. Defining `__eq__` without `__hash__` when objects go in sets (Python makes them unhashable)
5. Deep inheritance hierarchies (prefer composition)
6. Classes for things that should be simple functions

## Interview questions
1. Class vs object? What is `self`?
2. What does `__init__` do? Is it a constructor?
3. `__repr__` vs `__str__`?
4. `@classmethod` vs `@staticmethod` vs an instance method?
5. What is inheritance? Polymorphism? An abstract base class?
6. What does `@dataclass` generate? What does `frozen=True` do?
7. Composition vs inheritance?
8. The four pillars of OOP? *(Encapsulation, abstraction, inheritance, polymorphism.)*

## Try it yourself (answers in [20-solutions.md](20-solutions.md#09-oop-and-dataclasses))
1. Write a `BankAccount` class with `deposit`, `withdraw` (raise `ValueError` on insufficient funds) and a `balance` property.
2. Create a `Product` dataclass (product_id, name, category, price) and load `practice-data/products.csv` into a list of `Product` objects with the right types.
3. Add `__lt__` (or use `key=`) to sort the products by price descending.
4. Create a `Loader` abstract class with `load(rows) -> int`, plus two implementations: `PrintLoader` (prints the rows) and `CsvLoader(path)` (writes a CSV). Both return the number of rows.
5. Make a frozen `Customer` dataclass whose `__post_init__` rejects an empty name.

**Next:** [10-generators-decorators-context-managers.md](10-generators-decorators-context-managers.md)
