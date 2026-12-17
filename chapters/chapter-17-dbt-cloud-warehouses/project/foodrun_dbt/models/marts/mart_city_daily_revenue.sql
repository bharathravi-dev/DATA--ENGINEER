-- Jinja loop: one revenue column per payment method, generated at compile time
{% set methods = ['upi', 'card', 'cash', 'wallet'] %}
select
    order_date,
    restaurant_city as city,
    region,
    count(*)                                   as delivered_orders,
    round(sum(amount_rupees), 2)               as revenue
    {%- for m in methods %},
    round(sum(case when payment_method = '{{ m }}' then amount_rupees else 0 end), 2) as revenue_{{ m }}
    {%- endfor %}
from {{ ref('fct_orders') }}
where counts_as_revenue
group by all
