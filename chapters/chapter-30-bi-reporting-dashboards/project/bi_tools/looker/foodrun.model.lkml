# LookML for the FoodRun star schema (lesson 06). ⚠️ NOT RUN: needs a Looker instance.
connection: "foodrun_warehouse"
include: "*.view.lkml"

explore: fct_orders {
  label: "Orders"
  join: dim_date       { sql_on: ${fct_orders.date_key} = ${dim_date.date_key} ;;             relationship: many_to_one }
  join: dim_restaurant { sql_on: ${fct_orders.restaurant_key} = ${dim_restaurant.restaurant_key} ;; relationship: many_to_one }
  # Row-level security: each user only sees the cities in their user attribute
  access_filter: { field: dim_restaurant.city  user_attribute: allowed_cities }
}
