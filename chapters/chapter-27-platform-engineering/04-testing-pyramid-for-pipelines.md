# 04 · The Testing Pyramid for Pipelines, in CI/CD ⭐⭐

> Lab: [lab_04_testing_pyramid.py](project/labs/lab_04_testing_pyramid.py) · output: [results](project/results/labs/lab_04_testing_pyramid.txt) · code: [pipeline_under_test.py](project/pipeline_under_test.py), [tests/pyramid/](project/tests/pyramid/)

Ch 2 lesson 16 taught pytest. Ch 9 and Ch 19 added Spark tests and CI. This lesson is the platform standard: which tests a pipeline needs, at which level, and in which CI stage.

## 1. The three levels

```
            /\        data tests: checks on the OUTPUT of real runs (every run, also in prod)
           /  \       few, seconds to minutes, catch the world changing
          /----\
         /      \     integration tests: whole pipeline on fixture files
        /        \    a handful, seconds, catch wiring (joins, schemas, configs)
       /----------\
      /            \  unit tests: pure functions (parsing, cleaning, business rules)
     /______________\ many, milliseconds, catch logic bugs
```

| Level | In the lab | Runs |
|---|---|---|
| Unit | `net_amount` signs, `normalise_city` aliases (6 tests) | Every commit |
| Integration | Full pipeline on two CSV fixtures with DuckDB, compared to expected Gold (2 tests) | Every PR |
| Data | Keys unique, no nulls, Gold reconciles with Silver (3 tests) | Every run, in every environment |

## 2. Each layer catches what the one below can't

The lab injects three bugs with an environment variable and runs the stages in order, stopping at the first failure:

```
Bug A: refunds added instead of subtracted (logic bug)
  unit         FAIL   0.26s  1 failed, 5 passed
Bug B: join to restaurants drops orders from new restaurants (integration bug)
  unit         PASS   0.28s  6 passed
  integration  FAIL   1.02s  2 failed
Bug C: upstream sends duplicates; code is 'correct' but the data isn't (data bug)
  unit         PASS
  integration  PASS
  data         FAIL   1.08s  2 failed, 1 passed
```

Bug C is the important one. No amount of code testing catches it, because the code is right and the input changed. That is why data tests keep running in production after deploy (with Great Expectations, Soda, dbt tests or Delta constraints, Ch 20).

## 3. The CI/CD pipeline for a data product

1. **Lint and unit** (seconds): ruff, mypy, unit tests. Fail fast.
2. **Integration** (a minute): pipeline on fixtures, in a container, no cloud.
3. **Plan and policy** (a minute): `terraform plan`, policy gate (lesson 03).
4. **Deploy to test** and run on the masked sample; data tests must pass.
5. **Promote** the same artifact to prod; data tests run on every prod run and page on failure.

The golden path generates this workflow ([cli.py](project/platform_kit/cli.py) writes `.github/workflows/ci.yml`), so every team gets the same stages.

## 4. Practical rules
- Fixtures are tiny and hand-written so a reader can check the expected result by eye.
- Test business rules, not the framework. Don't unit-test that Spark can join.
- One integration test per output table is usually enough.
- Data tests need owners and severities: some block publishing (duplicate keys), some only warn (row count 20% low).
- Measure flakiness. A flaky test that everyone re-runs is worse than no test.

## Interview angle
"How do you test data pipelines?" Unit tests for transformation logic, integration tests on fixtures for wiring, data tests on real outputs for the changing world, all as CI stages that fail fast, with data tests also running in prod.

---

**Next:** [05 · Metadata, Catalog and Lineage Strategy](05-catalog-lineage-strategy.md)
