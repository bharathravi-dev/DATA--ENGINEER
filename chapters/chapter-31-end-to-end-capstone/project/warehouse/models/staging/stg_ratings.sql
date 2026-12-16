select rating_id, order_id, restaurant_id, stars, comment, rated_at
from {{ source('silver', 'ratings') }}
