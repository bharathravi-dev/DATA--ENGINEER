select
    order_id,
    customer_id,
    restaurant_id,
    cast(amount as decimal(10, 2))                 as amount,
    status,
    placed_at,
    updated_at,
    order_date                                      -- business day in Asia/Kolkata, set in silver
from {{ source('silver', 'orders') }}
