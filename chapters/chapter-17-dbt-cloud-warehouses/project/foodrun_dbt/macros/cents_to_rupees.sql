{% macro cents_to_rupees(column_name, scale=2) -%}
    round(cast({{ column_name }} as decimal(18, 2)) / 100, {{ scale }})
{%- endmacro %}
