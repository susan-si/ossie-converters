connection: "bigquery_prod"
include: "/views/*.view.lkml"

datagroup: nightly_etl {
  sql_trigger: SELECT MAX(loaded_at) FROM shop.public.etl_log ;;
  max_cache_age: "24 hours"
}
persist_with: nightly_etl

access_grant: can_see_refunds {
  user_attribute: department
  allowed_values: ["finance"]
}

explore: customers {
  label: "客户分析"
  description: "以客户为起点：可同时看收入、退款与件数"
  always_filter: {
    filters: [orders.order_date: "last 12 months"]
  }
  access_filter: {
    field: customers.region
    user_attribute: allowed_region
  }
  join: orders {
    type: left_outer
    relationship: one_to_many
    sql_on: ${customers.customer_id} = ${orders.customer_id} ;;
  }
  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
  }
  join: returns {
    type: left_outer
    relationship: one_to_many
    sql_on: ${customers.customer_id} = ${returns.customer_id} ;;
    required_access_grants: [can_see_refunds]
  }
}
