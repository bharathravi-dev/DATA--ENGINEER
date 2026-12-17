-- ephemeral: inlined as a CTE into the models that ref() it; never created in the warehouse
--
-- Point-in-time join: each order gets the restaurant's city AS IT WAS when the order was placed, from the SCD2
-- snapshot. Joining to the *current* dimension instead would make an incremental fct_orders inconsistent: old rows
-- keep the city from the day they were loaded, while a --full-refresh would rewrite them with today's city.
-- The first version of each restaurant is treated as valid from the beginning of time, so orders placed before
-- the snapshot first saw the restaurant still match.
with restaurant_versions as (
    select
        id                 as restaurant_id,
        name               as restaurant_name,
        city,
        cuisine,
        case when row_number() over (partition by id order by dbt_valid_from) = 1
             then timestamp '1900-01-01' else dbt_valid_from end            as valid_from,
        coalesce(dbt_valid_to, timestamp '9999-12-31')                      as valid_to
    from {{ ref('restaurants_snapshot') }}
)
select
    o.*,
    r.restaurant_name,
    r.city              as restaurant_city,
    r.cuisine,
    coalesce(cr.region, 'Unknown') as region
from {{ ref('stg_orders') }} o
left join restaurant_versions r
       on o.restaurant_id = r.restaurant_id
      and o.ordered_at >= r.valid_from
      and o.ordered_at <  r.valid_to
left join {{ ref('city_regions') }} cr on r.city = cr.city
