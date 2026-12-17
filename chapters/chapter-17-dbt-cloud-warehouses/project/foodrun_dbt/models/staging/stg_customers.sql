select
    id          as customer_id,
    full_name,
    lower(email) as email,
    city,
    created_at
from {{ source('foodrun_app', 'customers') }}
