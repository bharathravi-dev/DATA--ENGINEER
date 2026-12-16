select event_id, user_id, session_id, event_name, event_ts, event_date, platform, order_id
from {{ source('silver', 'events') }}
