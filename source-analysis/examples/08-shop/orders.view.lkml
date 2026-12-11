view: orders {
  sql_table_name: `shop.public.orders` ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }
  dimension: customer_id {
    hidden: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }
  dimension_group: order {
    type: time
    datatype: date
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }
  dimension: amount {
    type: number
    sql: ${TABLE}.amount ;;
    value_format_name: usd
  }
  dimension: amount_tier {
    type: tier
    tiers: [0, 50, 100]
    style: integer
    sql: ${amount} ;;
  }
  measure: revenue {
    label: "收入"
    type: sum
    sql: ${amount} ;;
    value_format_name: usd
    drill_fields: [order_id, order_date, amount]
  }
  measure: order_count {
    type: count
  }
  measure: avg_order_value {
    type: number
    sql: 1.0 * ${revenue} / NULLIF(${order_count}, 0) ;;
  }
}
