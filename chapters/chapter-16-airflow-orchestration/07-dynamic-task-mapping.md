# 07: Dynamic Task Mapping

> How many city files arrive today? You don't know when you write the DAG. Dynamic task mapping creates one task instance per item **at runtime**, each retried and logged separately, then collects their results.

## What you'll learn
- `.expand()` over a list returned by an upstream task
- `.partial()` for constant arguments, `.expand_kwargs()` for argument sets
- Collecting mapped results ("reduce"), naming mapped instances
- Limits: `max_map_length`, `max_active_tis_per_dag`

**DAG:** [project/dags/l07_dynamic_task_mapping.py](project/dags/l07_dynamic_task_mapping.py) · **Lab:** [project/labs/lab_07_dynamic_task_mapping.py](project/labs/lab_07_dynamic_task_mapping.py) · output [results/labs/lab_07_dynamic_task_mapping.txt](project/results/labs/lab_07_dynamic_task_mapping.txt)

---

## 1. Code
```python
@task
def discover(**ctx) -> list[str]:                       # returns 5 paths (or 2, depending on params)
    return lib.make_landing(ctx["ds"], cities=ctx["params"]["cities"], n_per_city=80)

@task(map_index_template="{{ city }}")                   # mapped instances show city names in the UI
def process(path: str, min_amount: float) -> dict: ...

results = process.partial(min_amount=50).expand(path=discover())    # one instance per path
summarize(results)                                                   # gets the list of all results
tag.expand_kwargs([{"city": "Pune", "tier": 1}, {"city": "Kochi", "tier": 2}])
```

## 2. Lab: same DAG, different shapes
```
run 1 (default params: 5 cities): process[0..4] success
    summarize: 5 mapped results, total revenue 308208.36
run 2 (conf cities = Pune, Delhi): process[0..1] success
    summarize: 2 mapped results, total revenue 118427.56
```
The graph was decided at runtime by `discover`'s output. Triggering with `conf` overrides `params` (lesson 13 in the solutions shows validation with `Param`).

## 3. Rules and limits
- Map over lists or dicts from upstream XComs or literals; you can map over several arguments (cross product) or zip them with `expand_kwargs`.
- `[core] max_map_length` (default 1024) caps instances per mapped task. Thousands of tiny mapped tasks overload the scheduler: batch items (map over chunks of 100 files).
- `max_active_tis_per_dag` on the task limits how many run at once (protect an API or a warehouse).
- A failed mapped instance can be retried or cleared alone.

## 4. Interview answer
> "Dynamic task mapping expands a task at runtime into one instance per element of an upstream result, with partial for constant arguments; a downstream task receives all results. I use it for per-file or per-partition work, batch items when there are thousands, and cap concurrency with max_active_tis_per_dag."

---

**Next:** [08: Retries, SLAs and Alerting](08-retries-slas-alerting.md)
