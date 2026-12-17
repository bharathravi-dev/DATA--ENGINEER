{% test positive_value(model, column_name) %}
-- custom generic test: returns the failing rows (a test passes when it returns 0 rows)
select * from {{ model }} where {{ column_name }} <= 0
{% endtest %}
