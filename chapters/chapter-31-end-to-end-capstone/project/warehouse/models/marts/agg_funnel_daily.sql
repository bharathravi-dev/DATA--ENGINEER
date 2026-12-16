-- Sessions reaching each funnel step, per day and platform.
with s as (
    select event_date, platform, session_id,
           max(case when event_name = 'app_open' then 1 else 0 end)     as opened,
           max(case when event_name = 'view_menu' then 1 else 0 end)    as viewed_menu,
           max(case when event_name = 'add_to_cart' then 1 else 0 end)  as added_to_cart,
           max(case when event_name = 'checkout' then 1 else 0 end)     as checked_out,
           max(case when event_name = 'order_placed' then 1 else 0 end) as ordered
    from {{ ref('fct_events') }}
    group by all
)
select event_date, platform,
       count(*) as sessions, sum(viewed_menu) as viewed_menu, sum(added_to_cart) as added_to_cart,
       sum(checked_out) as checked_out, sum(ordered) as ordered,
       round(sum(ordered) / count(*), 4) as conversion_rate
from s group by all
