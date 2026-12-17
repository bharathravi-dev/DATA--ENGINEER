-- singular test: total revenue in the mart must equal delivered order revenue in staging
with mart as (select round(sum(revenue), 2) as r from {{ ref('mart_city_daily_revenue') }}),
     src  as (select round(sum(amount_rupees), 2) as r from {{ ref('stg_orders') }}
              where status = 'delivered' and amount_rupees > {{ var('min_order_rupees') }})
select mart.r as mart_revenue, src.r as staging_revenue
from mart, src
where abs(coalesce(mart.r, 0) - coalesce(src.r, 0)) > 0.01
