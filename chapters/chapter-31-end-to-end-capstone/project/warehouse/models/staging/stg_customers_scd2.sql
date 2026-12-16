select
    customer_id,
    name                                            as customer_name,
    city,
    valid_from,
    coalesce(valid_to, timestamp '9999-12-31')      as valid_to,
    is_current
from {{ source('silver', 'customers_scd2') }}
