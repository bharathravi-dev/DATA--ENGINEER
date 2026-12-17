{{
  config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='merge',
    on_schema_change='append_new_columns'
  )
}}
-- incremental: the first run builds everything; later runs only process rows changed since the last load
-- and MERGE them on order_id (new orders inserted, refunded orders updated)
select
    order_id, customer_id, restaurant_id, ordered_at, order_date, amount_rupees, status, payment_method,
    restaurant_name, restaurant_city, cuisine, region, updated_at,
    status = 'delivered' and amount_rupees > {{ var('min_order_rupees') }} as counts_as_revenue
from {{ ref('int_orders_enriched') }}
{% if is_incremental() %}
where updated_at > (select coalesce(max(updated_at), '1900-01-01') from {{ this }})
{% endif %}
