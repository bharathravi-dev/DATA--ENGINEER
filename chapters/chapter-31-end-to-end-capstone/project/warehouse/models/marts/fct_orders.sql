-- One row per order, with the customer's city *at the time of the order* (SCD2 join)
-- and the restaurant's attributes. Net revenue = delivered orders only.
select
    o.order_id,
    o.order_date,
    o.placed_at,
    o.status,
    o.amount,
    case when o.status = 'delivered' then o.amount else 0 end  as net_revenue,
    o.restaurant_id,
    r.city                                                     as restaurant_city,
    r.cuisine,
    c.customer_sk,
    o.customer_id,
    c.city                                                     as customer_city_at_order,
    rt.stars
from {{ ref('stg_orders') }} o
join {{ ref('dim_restaurant') }} r using (restaurant_id)
left join {{ ref('dim_customer') }} c
  on c.customer_id = o.customer_id and o.placed_at >= c.valid_from and o.placed_at < c.valid_to
left join {{ ref('stg_ratings') }} rt using (order_id)
