{% test dbt_utils_style_unique_combination(model, columns) %}
-- like dbt_utils.unique_combination_of_columns, written here so the project has no package dependency
select {{ columns | join(', ') }}, count(*) as n
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
