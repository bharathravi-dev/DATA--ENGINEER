-- The dashboard's main table. Additive columns only; ratios are computed when read.
select
    order_date,
    restaurant_city                                        as city,
    count(*)                                               as all_orders,
    count(*) filter (where status = 'delivered')           as delivered_orders,
    count(*) filter (where status = 'cancelled')           as cancelled_orders,
    count(*) filter (where status = 'refunded')            as refunded_orders,
    sum(net_revenue)                                       as net_revenue,
    count(stars)                                           as ratings,
    sum(stars)                                             as stars_sum
from {{ ref('fct_orders') }}
group by all
