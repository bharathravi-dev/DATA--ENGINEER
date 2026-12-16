-- SCD type 2: one row per customer per city they lived in.
select
    md5(customer_id::varchar || '|' || valid_from::varchar) as customer_sk,
    customer_id, customer_name, city, valid_from, valid_to, is_current
from {{ ref('stg_customers_scd2') }}
