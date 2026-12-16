-- SCD2 rule: exactly one current version per customer, and versions never overlap.
select customer_id from {{ ref('dim_customer') }}
group by customer_id
having count(*) filter (where is_current) <> 1
union all
select a.customer_id
from {{ ref('dim_customer') }} a
join {{ ref('dim_customer') }} b
  on a.customer_id = b.customer_id and a.customer_sk < b.customer_sk
 and a.valid_from < b.valid_to and b.valid_from < a.valid_to
