view: fct_orders {
  sql_table_name: gold.fct_orders ;;

  dimension: order_id   { primary_key: yes  type: number  sql: ${TABLE}.order_id ;; }
  dimension: date_key   { hidden: yes  type: number  sql: ${TABLE}.date_key ;; }
  dimension: restaurant_key { hidden: yes  type: number  sql: ${TABLE}.restaurant_key ;; }
  dimension: status     { type: string  sql: ${TABLE}.status ;; }
  dimension: is_late    { type: yesno   sql: ${TABLE}.is_late ;; }

  measure: net_revenue {
    description: "Delivered orders only. Finance's definition."
    type: sum  sql: ${TABLE}.amount ;;  filters: [status: "delivered"]  value_format_name: decimal_0
  }
  measure: delivered_orders { type: count  filters: [status: "delivered"] }
  measure: aov {
    type: number  sql: ${net_revenue} / NULLIF(${delivered_orders}, 0) ;;  value_format_name: decimal_2
  }
  measure: cancellation_rate {
    type: number  value_format_name: percent_1
    sql: 1.0 * COUNT(CASE WHEN ${status} = 'cancelled' THEN 1 END) / NULLIF(COUNT(*), 0) ;;
  }
}
