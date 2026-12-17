-- staging: one model per source table. Rename, cast, convert units. No joins, no business logic.
with source as (
    select * from {{ source('foodrun_app', 'orders') }}
)
select
    id                                   as order_id,
    customer_id,
    restaurant_id,
    ordered_at,
    cast(ordered_at as date)             as order_date,
    {{ cents_to_rupees('amount_cents') }} as amount_rupees,
    lower(status)                        as status,
    payment_method,
    updated_at
from source
