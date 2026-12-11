import duckdb
c = duckdb.connect()
c.execute("""
create table customers(customer_id varchar, region varchar);
insert into customers values ('c1','EAST'),('c2','WEST');
create table orders(order_id varchar, customer_id varchar, amount int);
insert into orders values ('o1','c1',100),('o2','c1',50),('o3','c2',80);
create table order_items(item_id varchar, order_id varchar, qty int);
insert into order_items values ('i1','o1',1),('i2','o1',2),('i3','o2',1),('i4','o3',4);
create table returns(return_id varchar, customer_id varchar, refund int);
insert into returns values ('r1','c1',10),('r2','c1',20),('r3','c1',5);
""")
def q(title, sql):
    print("==", title); print(sql.strip()); print(c.sql(sql).fetchall())
q("正确：订单金额按地区", "select c.region, sum(o.amount) from orders o join customers c using(customer_id) group by 1 order by 1")
q("扇出：再 join 明细后 SUM(amount)", "select c.region, sum(o.amount) revenue, sum(i.qty) qty from orders o join customers c using(customer_id) join order_items i using(order_id) group by 1 order by 1")
q("鸿沟：订单与退货经客户连接", "select c.region, sum(o.amount) revenue, sum(r.refund) refunds from customers c left join orders o using(customer_id) left join returns r using(customer_id) group by 1 order by 1")
q("对称聚合（Looker 思路）", """
select c.region,
  sum(distinct (hash(o.order_id)::hugeint * 1000000 + o.amount)) - sum(distinct hash(o.order_id)::hugeint * 1000000) as revenue,
  sum(i.qty) qty
from orders o join customers c using(customer_id) join order_items i using(order_id) group by 1 order by 1""")
q("分支 + 拼接（Ossie L3 lowering 思路）", """
with b_orders as (select c.region, sum(o.amount) revenue from orders o left join customers c using(customer_id) group by 1),
     b_returns as (select c.region, sum(r.refund) refunds from returns r left join customers c using(customer_id) group by 1)
select coalesce(b_orders.region,b_returns.region) region, revenue, refunds
from b_orders full join b_returns on b_orders.region is not distinct from b_returns.region order by 1""")
q("三分支（与 compile-wide-table-query 结构相同）", """
with b_o as (select c.region, sum(o.amount) revenue from orders o left join customers c using(customer_id) group by 1),
     b_r as (select c.region, sum(r.refund) refunds from returns r left join customers c using(customer_id) group by 1),
     b_i as (select c.region, sum(i.qty) units from order_items i left join orders o using(order_id) left join customers c on o.customer_id=c.customer_id group by 1)
select coalesce(b_o.region,b_r.region,b_i.region) region, revenue, refunds, units
from b_o full join b_r on b_o.region is not distinct from b_r.region
full join b_i on coalesce(b_o.region,b_r.region) is not distinct from b_i.region order by 1""")
