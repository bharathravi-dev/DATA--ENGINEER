select restaurant_id, name as restaurant_name, city, cuisine
from {{ source('silver', 'restaurants') }}
