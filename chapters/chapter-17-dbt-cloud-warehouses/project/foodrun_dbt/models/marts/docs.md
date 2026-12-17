{% docs fct_orders %}
One row per order, incrementally maintained.

- **Grain:** order_id
- **Revenue rule:** `counts_as_revenue` = delivered and amount above `var('min_order_rupees')`
- **Updates:** refunds arrive as updates in the source; the incremental MERGE on `order_id` applies them.
{% enddocs %}
