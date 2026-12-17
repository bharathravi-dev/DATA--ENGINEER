-- analyses are compiled (dbt compile) but never run: handy for ad-hoc SQL that uses ref()
select restaurant_name, count(*) as orders, sum(amount_rupees) as revenue
from {{ ref('fct_orders') }}
where counts_as_revenue
group by 1 order by revenue desc limit 5
