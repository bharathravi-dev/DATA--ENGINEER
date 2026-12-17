-- current version of each restaurant, taken from the SCD2 snapshot (the snapshot keeps the source's column names)
select id as restaurant_id, name as restaurant_name, city, cuisine, dbt_valid_from as valid_from
from {{ ref('restaurants_snapshot') }}
where dbt_valid_to is null
