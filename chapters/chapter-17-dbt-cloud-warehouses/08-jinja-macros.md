# 08: Jinja and Macros

> dbt models are templates. Jinja adds variables, loops, conditions and reusable functions (macros) to SQL, so you write logic once and dbt compiles plain SQL for the warehouse.

## What you'll learn
- Jinja syntax in dbt: `{{ }}`, `{% %}`, `{# #}`
- Writing and calling macros; `run-operation`
- `var()`, `env_var()`, `target`, `this`, `is_incremental()`
- Packages (`dbt_utils`), overriding built-in macros (`generate_schema_name`)
- When Jinja hurts readability

**Lab:** [project/labs/lab_08_jinja_macros.py](project/labs/lab_08_jinja_macros.py) · output [results/labs/lab_08_jinja_macros.txt](project/results/labs/lab_08_jinja_macros.txt)

---

## 1. Syntax
| Syntax | Meaning | Example |
|---|---|---|
| `{{ ... }}` | print an expression | `{{ ref('stg_orders') }}`, `{{ var('min_order_rupees') }}` |
| `{% ... %}` | statement: set, if, for, macro | `{% set methods = ['upi', 'card'] %}` |
| `{# ... #}` | comment, removed at compile | `{# TODO #}` |
| `{%- ... -%}` | strip surrounding whitespace | keeps compiled SQL tidy |

## 2. A loop that writes columns
```sql
-- models/marts/mart_city_daily_revenue.sql
{% set methods = ['upi', 'card', 'cash', 'wallet'] %}
select
    order_date, restaurant_city as city, region,
    count(*)                       as delivered_orders,
    round(sum(amount_rupees), 2)   as revenue
    {%- for m in methods %},
    round(sum(case when payment_method = '{{ m }}' then amount_rupees else 0 end), 2) as revenue_{{ m }}
    {%- endfor %}
from {{ ref('fct_orders') }}
where counts_as_revenue
group by all
```
Compiled (lab 08):
```
round(sum(case when payment_method = 'upi' then amount_rupees else 0 end), 2) as revenue_upi,
round(sum(case when payment_method = 'card' then amount_rupees else 0 end), 2) as revenue_card, ...
```
The list could also come from the data at compile time with `run_query` (`dbt_utils.get_column_values`), at the cost of a query during every compile.

## 3. Macros
```sql
-- macros/cents_to_rupees.sql
{% macro cents_to_rupees(column_name, scale=2) -%}
    round(cast({{ column_name }} as decimal(18, 2)) / 100, {{ scale }})
{%- endmacro %}
```
Used in `stg_orders` as `{{ cents_to_rupees('amount_cents') }}`. One place to fix if the rounding rule changes.

**Macros that run SQL** (`run_query`) and are called directly with `dbt run-operation`:
```sql
{% macro grant_select(role) %}
  {% set rel = run_query("select table_schema || '.' || table_name from information_schema.tables where table_schema = 'marts'") %}
  {% for row in rel.rows %}
    {{ log("grant select on " ~ row[0] ~ " to role " ~ role ~ ";", info=True) }}
  {% endfor %}
{% endmacro %}
```
```
$ dbt run-operation grant_select --args '{role: analyst}'
grant select on marts.dim_customers to role analyst; ...
```
(Here it only logs, because DuckDB has no GRANT. On Snowflake you'd `run_query` the grant, or better use the built-in `grants:` config on models.) Typical operational macros: grants, dropping stale CI schemas, cloning, vacuum/optimize, unloading.

**Hooks** run SQL around models or runs: `pre_hook`, `post_hook` in a model config, `on-run-start`/`on-run-end` in `dbt_project.yml`.

## 4. Context you'll use
| Name | What | Example |
|---|---|---|
| `var('x', default)` | project variable, override with `--vars` | lab: `--vars '{min_order_rupees: 500}'` changed revenue from 2,141,761.35 (2,703 orders) to 1,904,578.11 (1,895 orders) without editing SQL |
| `env_var('X', default)` | environment variable | DB path in `profiles.yml`; secrets must use `env_var('DBT_ENV_SECRET_...')` |
| `target.name`, `target.schema`, `target.type` | the active connection | `{% if target.name == 'dev' %} limit 1000 {% endif %}` to build dev on a sample |
| `this` | the current model's relation | incremental filters |
| `is_incremental()` | true on incremental runs of an existing table | lesson 05 |
| `adapter.dispatch` | pick a macro per warehouse | cross-database packages |

## 5. Packages and overriding dbt
```yaml
# packages.yml   (then: dbt deps)
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.3.0", "<2.0.0"]      # ⚠️ VERIFY current version
```
`dbt_utils` gives `generate_surrogate_key`, `unique_combination_of_columns`, `date_spine`, `pivot`, `star` and more. This project avoids package downloads, so `tests/generic/dbt_utils_style_unique_combination.sql` re-implements one test.

**Overriding a built-in macro**: by default dbt names custom schemas `<target_schema>_<custom>` (e.g. `main_marts`). This project wants plain `staging`/`marts`:
```sql
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
```
In a team, keep the default behaviour in dev (each developer gets `dbt_alice_marts`) and use plain names only in prod: `{% if target.name == 'prod' %}`.

## 6. Don't overdo it
- If a model is more Jinja than SQL, nobody can review it. Prefer readable SQL with a couple of macros.
- Always read `target/compiled/` when debugging; test macros with `dbt compile --inline "select {{ cents_to_rupees('amount_cents') }}"` (the chapter's pytest does exactly this).

## 7. Interview answer
> "Jinja makes dbt models templates: ref and source for dependencies, var and env_var for configuration, target for environment-specific logic, loops to generate repetitive SQL. Macros are reusable functions, either returning SQL snippets or running SQL via run_query and run-operation for operational tasks like grants. I use packages like dbt_utils instead of reinventing, override generate_schema_name for environment-specific schemas, and keep Jinja light so models stay reviewable."

---

**Next:** [09: dbt with Databricks and Snowflake, Environments and Slim CI](09-dbt-databricks-snowflake-ci.md)
