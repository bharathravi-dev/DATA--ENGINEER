# Chapter 4 Project: E-commerce Star Schema (PostgreSQL)

Builds a tested star schema from the Chapter 1 shop database:
`dim_date`, `dim_product` (SCD1), `dim_customer` (SCD2), `fact_sales` (order-line grain).

The full walkthrough is in [../15-case-study-ecommerce-warehouse.md](../15-case-study-ecommerce-warehouse.md).

## Run
```bash
createdb dw_practice
./run_all.sh -d dw_practice          # add -h HOST -p PORT -U USER as needed
```
It loads the source (`../../chapter-01-sql/sample-data/postgresql.sql`) into the `public` schema, recreates the `dw` schema, runs three incremental loads (as of 2026-01-31, 2026-02-15, 2026-03-31) plus an idempotent rerun, then runs the tests and the reports.

## Files
| File | Purpose |
|---|---|
| `sql/01_schema.sql` | DDL, constraints, unknown members, run log |
| `sql/02_load_dim_date.sql` | Calendar with fiscal year (April–March) |
| `sql/03_load_dim_product.sql` | SCD1 upsert |
| `sql/04_load_dim_customer_scd2.sql` | SCD2 load as of `-v load_date=YYYY-MM-DD` |
| `sql/05_load_fact_sales.sql` | Point-in-time fact upsert |
| `sql/06_tests.sql` | 8 model tests; exits non-zero on failure |
| `sql/07_reports.sql` | Business queries |
| `run_all.sh` | End-to-end runner |

Run a single step yourself: `psql -d dw_practice -v load_date=2026-03-31 -f sql/05_load_fact_sales.sql`
