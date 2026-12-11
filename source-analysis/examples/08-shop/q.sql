CREATE OR REPLACE TEMPORARY VIEW shop__customers WITH METRICS LANGUAGE YAML AS $$
version: '1.1'
source: shop.public.customers
comment: 客户维表
dimensions:
- name: customer_id
  expr: customer_id
- name: region
  expr: region
  comment: 客户所在大区
  synonyms:
  - 大区
  - 地区
$$;

CREATE OR REPLACE TEMPORARY VIEW shop__orders WITH METRICS LANGUAGE YAML AS $$
version: '1.1'
source: shop.public.orders
comment: 订单事实表，一行一个订单
dimensions:
- name: order_id
  expr: order_id
- name: customer_id
  expr: customer_id
- name: order_date
  expr: order_date
- name: amount
  expr: amount
measures:
- name: revenue
  expr: SUM(amount)
  comment: 订单收入
  synonyms:
  - 销售额
  - 收入
  - GMV
- name: order_count
  expr: COUNT(*)
$$;

CREATE OR REPLACE TEMPORARY VIEW shop__order_items WITH METRICS LANGUAGE YAML AS $$
version: '1.1'
source: shop.public.order_items
dimensions:
- name: item_id
  expr: item_id
- name: order_id
  expr: order_id
- name: qty
  expr: qty
measures:
- name: units
  expr: SUM(qty)
$$;

CREATE OR REPLACE TEMPORARY VIEW shop__returns WITH METRICS LANGUAGE YAML AS $$
version: '1.1'
source: shop.public.returns
dimensions:
- name: return_id
  expr: return_id
- name: customer_id
  expr: customer_id
- name: refund
  expr: refund
measures:
- name: refunds
  expr: SUM(refund)
$$;

WITH b_orders AS (
  SELECT
    customers.region,
    1 AS present,
    MEASURE(orders.revenue) AS revenue
  FROM shop__orders AS orders
  LEFT JOIN shop__customers AS customers
    ON orders.customer_id = customers.customer_id
  GROUP BY
    customers.region
), b_returns AS (
  SELECT
    customers.region,
    1 AS present,
    MEASURE(returns.refunds) AS refunds
  FROM shop__returns AS returns
  LEFT JOIN shop__customers AS customers
    ON returns.customer_id = customers.customer_id
  GROUP BY
    customers.region
), b_order_items AS (
  SELECT
    customers.region,
    1 AS present,
    MEASURE(order_items.units) AS units
  FROM shop__order_items AS order_items
  LEFT JOIN shop__orders AS orders
    ON order_items.order_id = orders.order_id
  LEFT JOIN shop__customers AS customers
    ON orders.customer_id = customers.customer_id
  GROUP BY
    customers.region
), e_orders AS (
  SELECT
    MEASURE(orders.revenue) AS revenue
  FROM shop__orders AS orders
  WHERE
    FALSE
), e_returns AS (
  SELECT
    MEASURE(returns.refunds) AS refunds
  FROM shop__returns AS returns
  WHERE
    FALSE
), e_order_items AS (
  SELECT
    MEASURE(order_items.units) AS units
  FROM shop__order_items AS order_items
  WHERE
    FALSE
)
SELECT
  COALESCE(b_orders.region, b_returns.region, b_order_items.region) AS region,
  CASE WHEN b_orders.present IS NULL THEN e_orders.revenue ELSE b_orders.revenue END AS revenue,
  CASE
    WHEN b_returns.present IS NULL
    THEN e_returns.refunds
    ELSE b_returns.refunds
  END AS refunds,
  CASE
    WHEN b_order_items.present IS NULL
    THEN e_order_items.units
    ELSE b_order_items.units
  END AS units
FROM b_orders
FULL JOIN b_returns
  ON b_orders.region IS NOT DISTINCT FROM b_returns.region
FULL JOIN b_order_items
  ON COALESCE(b_orders.region, b_returns.region) IS NOT DISTINCT FROM b_order_items.region
CROSS JOIN e_orders
CROSS JOIN e_returns
CROSS JOIN e_order_items;
