-- The rollup must add up to the fact table, to the paisa.
select 'net_revenue' as metric
from (select sum(net_revenue) as a from {{ ref('agg_daily_city') }}) x,
     (select sum(net_revenue) as b from {{ ref('fct_orders') }}) y
where abs(a - b) > 0.001
