{# run with: dbt run-operation grant_select --args '{role: analyst}'  (prints the statements; DuckDB has no GRANT) #}
{% macro grant_select(role) %}
  {% set rel = run_query("select table_schema || '.' || table_name from information_schema.tables where table_schema = 'marts' order by 1") %}
  {% for row in rel.rows %}
    {{ log("grant select on " ~ row[0] ~ " to role " ~ role ~ ";", info=True) }}
  {% endfor %}
{% endmacro %}
