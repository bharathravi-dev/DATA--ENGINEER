MODEL (
  name foodrun.orders,
  kind VIEW,
  description 'Raw FoodRun orders read from Parquet'
);

SELECT order_id, restaurant_id, city, rider_id, status, amount, placed_ts, delivery_min
FROM read_parquet(@orders_path)
