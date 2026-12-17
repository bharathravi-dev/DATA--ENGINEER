select
    id        as restaurant_id,
    name      as restaurant_name,
    city,
    cuisine,
    updated_at
from {{ source('foodrun_app', 'restaurants') }}
