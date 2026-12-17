with orders as (
    select customer_id, count(*) as lifetime_orders, sum(amount_rupees) filter (where status = 'delivered') as lifetime_value,
           min(order_date) as first_order_date, max(order_date) as last_order_date
    from {{ ref('stg_orders') }}
    group by 1
)
select
    c.customer_id, c.full_name, c.email, c.city,
    coalesce(o.lifetime_orders, 0)  as lifetime_orders,
    coalesce(o.lifetime_value, 0)   as lifetime_value,
    o.first_order_date, o.last_order_date
from {{ ref('stg_customers') }} c
left join orders o using (customer_id)
