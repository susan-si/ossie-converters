# 08 · Ossie 到底解决什么问题：从 Looker / LookML 看语义层，以及维度、度量、Explore、本体之间的关系

> 前面几篇大多从源码与工程角度切入。本篇不讲工程，只讲**问题本身**：
>
> 1. 为什么“同一个指标”在不同工具里会得到不同的数字？根因有哪些？
> 2. 语义层是怎么一步步出现的？为什么有了语义层还需要 Ossie？
> 3. Looker 和 LookML 是语义层最典型的实现之一：它们怎么工作、怎么用、和 Ossie 怎样对应？
> 4. 本体、维度、度量、Explore、关系、粒度……这些词各自是什么意思，彼此是什么关系？
>
> 本篇的数字与产物都由本文作者在当前环境中实际运行得到：
>
> - DuckDB 演示数据（第 1 节）；
> - 一份能通过 `validate.py` 的 Ossie 模型和一份本体；
> - `ossie-bigquery` 生成的 LookML，已用 `lkml` 解析器检查；
> - `ossie-databricks` 编译出的宽表 SQL。
>
> **关于 Looker 部分的说明：** Looker 的功能描述依据 Looker 官方文档的公开内容。写作环境无法访问 `docs.cloud.google.com`，所以没能逐条与最新版本核对。具体参数名请以官方文档为准，涉及处会另外标注。

![同一个销售额，四个数字](images/08-one-kpi.svg)

---

## 1. 一个指标，四个数字

先看一个最小的例子。一家商店有四张表：

```text
customers(customer_id, region)          c1 EAST, c2 WEST
orders(order_id, customer_id, amount)   o1 c1 100, o2 c1 50, o3 c2 80
order_items(item_id, order_id, qty)     i1 o1 1, i2 o1 2, i3 o2 1, i4 o3 4
returns(return_id, customer_id, refund) r1 c1 10, r2 c1 20, r3 c1 5
```

问题是：**“EAST 大区的销售额是多少？”** 正确答案是 100 + 50 = **150**。下面四种做法都是现实中常见的，它们在 DuckDB 里的实测结果如下：

| 谁 | 怎么算 | 结果 | 错在哪 |
|---|---|---:|---|
| 有语义层的仪表盘 | `SUM(orders.amount)` | **150** | — |
| 分析师手写 SQL，为了同时看件数，顺手 join 了明细 | `orders ⋈ order_items` 后 `SUM(amount)` | **250** | **扇出**：o1 有两条明细，100 被加了两次 |
| 另一个仪表盘，为了同时看退款，经客户 join 了退货 | `customers ⋈ orders ⋈ returns` | **450**（退款 70） | **鸿沟陷阱**：两个订单 × 三笔退货，两边同时被放大 |
| AI 助手 | `SUM(amount) − SUM(refund)` | **115** | **定义漂移**：它“觉得”销售额应该扣掉退款 |

![扇出与鸿沟陷阱](images/08-fanout-chasm.svg)

实测 SQL 与输出：

```sql
-- 扇出
select c.region, sum(o.amount) revenue, sum(i.qty) qty
from orders o join customers c using(customer_id) join order_items i using(order_id)
group by 1;                     -- [('EAST', 250, 4), ('WEST', 80, 4)]

-- 鸿沟陷阱
select c.region, sum(o.amount) revenue, sum(r.refund) refunds
from customers c left join orders o using(customer_id) left join returns r using(customer_id)
group by 1;                     -- [('EAST', 450, 70), ('WEST', 80, None)]
```

这四个数字里，三个是错的，而且**没有一个会报错**。数据库忠实地执行了每一条 SQL，错误发生在“业务问题 → SQL”的翻译环节。Ossie 想解决的，就是这个环节在**不同工具之间**的一致性。

---

## 2. 五个根因

![五个根因](images/08-root-causes.svg)

| 根因 | 本质 | 为什么难 |
|---|---|---|
| ① 定义漂移 | 口径（含不含退款、税、取消单）没有一处权威定义 | 每个工具、每个人都写一遍，久而久之必然分叉 |
| ② 粒度与连接 | SQL 的 `JOIN` 会复制行，`SUM` 不知道哪些行是复制品 | 复制只在特定的基数组合下发生，样本数据上常常看不出来 |
| ③ 时间语义 | 周从周一还是周日开始；时区；日期与时间戳 | 各数据库默认不同：BigQuery 的 `WEEK` 从周日开始，Ossie 规定周从周一开始 |
| ④ 空值与空集 | `COUNT` 空集得 0，`SUM` 空集得 NULL；NULL 能否作为分组 | 改写 SQL 时很容易改变空集行为（第 11 篇 interop 就抓到过 `COUNT` → `SUM(CASE…)` 导致的差异） |
| ⑤ 名字与含义 | “客户”是下单人还是付款人；“销售额”“收入”“GMV”是不是一回事 | 这是人与人、人与 AI 之间的交流问题，SQL 本身表达不了 |

这五个根因可以分成两类：

- **① 和 ⑤ 是“交流”问题。** 需要一个所有工具都能读写的定义，并附带人和 AI 能读懂的说明。
- **② ③ ④ 是“计算”问题。** 即使两个工具读到同一份定义，生成的 SQL 也可能不同。所以需要规定“这个定义被查询时，必须得到什么结果”。

只解决交流问题，就是一个“共享的 YAML 格式”：两个工具读到同一个 `SUM(amount)`，仍可能一个算出 150、一个算出 250。只解决计算问题，就是某一个产品的语义层：它在自己的产品里能算对，但定义被锁在产品里。**Ossie 同时规定两件事**，这是它与“又一个语义层”或“又一个格式”的根本区别。

---

## 3. 语义层：一个被反复发明的答案

![语义层的演进](images/08-evolution.svg)

“语义层”这个想法并不新。它的历史大致可以分为四个阶段：

1. **每张报表写自己的 SQL。** 口径散落在几百条 SQL 里，改一个口径就要改几百处。
2. **BI 工具内置语义层。** 例如 Business Objects 的 Universe、Looker 的 LookML、Power BI 的语义模型、Tableau 的数据源。口径集中定义，SQL 由工具自动生成；但定义**只对这个产品生效**。
3. **独立的（“无头”）语义层。** dbt MetricFlow、Cube、AtScale，以及数仓自带的语义对象（Snowflake 语义视图、Databricks 指标视图），让多个 BI 共享一处定义。但每家的格式不同，**语义细节也不同**。例如第 12 篇提到 MetricFlow 会把 `COUNT` 改写成 `SUM(CASE…)`。
4. **语义层之间的标准。** 一家公司里常常同时存在 Looker、dbt、Snowflake 语义视图和 AI 助手，每个都自称“单一事实来源”，于是有了好几个事实来源。Ossie（原名 Open Semantic Interchange，OSI）不打算成为第 N+1 个语义层，而是给出：
   - **交换格式**：L1，由 ossie-converters 的转换器负责进出各工具；
   - **查询语义**：L2 / L3，加上合规夹具；
   - **含义层**：`ai_context` 与 L4 本体。

README 对问题的表述，正好对应第 2 节的根因：

> - **Metric Drift**: The same KPI is defined differently across dashboards and platforms, leading to conflicting numbers and eroded trust in data.
> - **Manual Translation**: Teams spend significant effort manually reconciling semantic definitions when data moves between systems.
> - **AI Hallucinations**: When AI agents encounter conflicting or incomplete business logic across tools, they produce unreliable outputs grounded in inconsistent data definitions.
> - **Integration Debt**: Every new tool added to the stack requires custom integration work, creating a web of brittle, point-to-point connectors.

---

## 4. Ossie 的三重回答

![三重回答](images/08-answers.svg)

| 层 | 回答什么 | 可测试的承诺（`core-spec/spec_layers.md` 原文） | 对应根因 |
|---|---|---|---|
| L1 模型定义 | 定义长什么样，怎么在工具之间交换 | expressions in an Ossie model evaluate identically on any conforming engine | ① ③ ⑤ |
| L2 关系查询接口 | 用 SQL 查询时，度量怎么求值 | measures are evaluated without duplication regardless of how they are queried | ② ④ |
| L3 宽表查询接口 | 只说维度、度量和过滤时，引擎怎么选连接路径 | 宽表查询被定义为等价于一个 L2 查询，所以继承 L2 的保证 | ② ④ |
| L4 本体 | 业务世界里有什么、它们是什么关系 | 由本体工作组定义，SQL 难以自然表达的概念 | ⑤ |

L2 规范对扇出和鸿沟陷阱的表述（`relational_semantics.md` 第 8.3 节）：

> **Fan-out (double counting).** Joining a measure relation to a finer-grained table (one source row -> many joined rows) does not inflate the measure; each source row is counted once.
>
> **Chasm trap.** Joining two independent fact relations through a shared field does not produce cross-product inflation; each measure aggregates over its own source rows independently and the results are combined afterward.

第 1 节里错误的 250 和 450，在 Ossie 的语义下**不可能出现**。不是因为写 SQL 的人更小心，而是规范规定了 `AGG(revenue)` 只能按 orders 自己的源行聚合，引擎必须保证这一点。第 02 篇讲了参考求值策略，第 05 篇讲了用合规夹具钉死结果的方法。

---

## 5. Looker 与 LookML

Looker 是“BI 内置语义层”这一代里最有代表性的产品。它的核心理念与 Ossie 高度相似：**口径写一次，SQL 由系统生成，用户只选字段**。理解 Looker，能帮助理解 Ossie 想推广到全行业的东西，也能看清两者的差别。

### 5.1 Looker 是什么

![Looker 架构](images/08-looker-arch.svg)

- **不抽取数据（in-database）。** Looker 本身不存业务数据，它把用户在界面上的选择编译成 SQL，交给 BigQuery、Snowflake、Redshift、Postgres 等数据库执行。
- **LookML 是“编译器的输入”。** 建模者用 LookML 描述“有哪些表、哪些字段可以分组、哪些可以聚合、表之间怎么连”，Looker 据此为每次查询生成 SQL。
- **一切在 Git 里。** LookML 项目是 Git 仓库。开发模式下每个开发者在自己的分支上改，校验通过后部署到生产。
- **消费方式很多：**
  - Explore 自助分析界面；
  - 保存的 Look 和仪表盘（可以定时投递、设置告警）；
  - API / SDK 与嵌入式分析；
  - 面向外部工具的 SQL 接口（Open SQL Interface，通过 JDBC 让其他 BI 以 SQL 访问 Explore）；
  - 以 LookML 模型为依据的 Gemini 对话式分析。

上图左下角是一次查询的生命周期。关键在第 ② 和第 ③ 步：

- Looker **只 join 被选字段需要的 view**；
- 并依据 join 上声明的 `relationship`（基数）判断是否可能扇出，必要时对度量使用**对称聚合**（第 5.4 节）。

### 5.2 LookML 的对象层级

![LookML 对象层级](images/08-lookml-objects.svg)

| 对象 | 写在哪 | 作用 | 关键参数 |
|---|---|---|---|
| project | `manifest.lkml` | 整个 LookML 项目 | 常量、远程依赖、本地化 |
| model | `*.model.lkml` | 一个数据库连接上的一组 explore | `connection`、`include`、`datagroup`、`persist_with`、`access_grant`、`explore` |
| explore | model 文件内 | 用户分析的**起点**和**可连接的范围** | `join`、`always_filter`、`sql_always_where`、`access_filter`、`fields`、`aggregate_table` |
| join | explore 内 | 从起点出发能连到哪些 view、怎么连 | `sql_on` / `foreign_key`、`relationship`、`type`、`from`、`fields` |
| view | `*.view.lkml` | 一张表或一段 SQL 的语义包装 | `sql_table_name` 或 `derived_table`、`extends`、refinement（`+view`）、`set` |
| dimension | view 内 | 行级字段：可分组、可过滤 | `type`、`sql`、`primary_key`、`hidden`、`label`、`description` |
| dimension_group | view 内 | 一列时间展开成一组维度 | `type: time` + `timeframes`、`type: duration`、`datatype`、`convert_tz` |
| measure | view 内 | 聚合 | `type`（sum / average / count / count_distinct / min / max / number …）、`sql`、`filters`、`value_format`、`drill_fields` |
| filter / parameter | view 内 | 只用于过滤的字段 / 用户输入值 | 配合 Liquid 模板改写 SQL |

几个记号：

- `${TABLE}`：本 view 的表；
- `${field}`：本 view 的字段；
- `${view.field}`：其他 view 的字段；
- `;;`：一段 SQL 的结束。

### 5.3 一个完整的 LookML 例子

下面是本文作者为第 1 节的数据手写的 LookML，已用 `lkml` 解析器检查语法。**model 文件**（`shop.model.lkml`）：

```lookml
connection: "bigquery_prod"
include: "/views/*.view.lkml"

datagroup: nightly_etl {                      # 缓存策略：ETL 日志变化时失效
  sql_trigger: SELECT MAX(loaded_at) FROM shop.public.etl_log ;;
  max_cache_age: "24 hours"
}
persist_with: nightly_etl

access_grant: can_see_refunds {              # 字段 / join 级权限
  user_attribute: department
  allowed_values: ["finance"]
}

explore: customers {                          # 以“客户”为起点
  label: "客户分析"
  description: "以客户为起点：可同时看收入、退款与件数"
  always_filter: {                            # 用户必须带这个过滤（可改值，不能删）
    filters: [orders.order_date: "last 12 months"]
  }
  access_filter: {                            # 行级安全：按用户属性限定大区
    field: customers.region
    user_attribute: allowed_region
  }
  join: orders {
    type: left_outer
    relationship: one_to_many                 # 一个客户多个订单 → 可能扇出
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
    required_access_grants: [can_see_refunds] # 只有财务能看到退货
  }
}
```

**view 文件**（`orders.view.lkml`）：

```lookml
view: orders {
  sql_table_name: `shop.public.orders` ;;

  dimension: order_id {
    primary_key: yes                          # 对称聚合的前提
    type: string
    sql: ${TABLE}.order_id ;;
  }
  dimension: customer_id {
    hidden: yes
    type: string
    sql: ${TABLE}.customer_id ;;
  }
  dimension_group: order {                    # 生成 order_date / order_week / order_month …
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
  dimension: amount_tier {                    # 分档维度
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
  measure: avg_order_value {                  # 由其他度量计算
    type: number
    sql: 1.0 * ${revenue} / NULLIF(${order_count}, 0) ;;
  }
}
```

逐项说明几个最重要的设计：

- **`primary_key: yes` 不是可有可无的。** 它告诉 Looker“这个 view 一行是什么”，即粒度。没有它，Looker 无法在扇出时去重。
- **`relationship` 是语义，不是装饰。** 写成 `many_to_one` 还是 `one_to_many`，决定了 Looker 会不会对某个 view 的度量启用对称聚合。写错了就会静默错数。
- **explore 决定“能把哪些字段放在一起问”。** 用户在 `customers` 这个 explore 里，能同时选 `customers.region`、`orders.revenue`、`returns.refunds`。
- **`always_filter`、`access_filter`、`access_grant` 是治理能力。** 口径和权限都在模型里声明，而不是写在每张报表里。

### 5.4 Explore 里的一次查询，以及对称聚合

用户在 `customers` explore 里勾选 `customers.region`、`orders.revenue`、`returns.refunds`、`order_items.units`，点“运行”。Looker 会：

1. 只 join 需要的三个 view；
2. 发现 `orders`、`returns`、`order_items` 都处在 `one_to_many` 的“多”侧，这些 view 的度量可能被放大；
3. 对这些度量使用**对称聚合**（symmetric aggregates）。

![对称聚合与分支拼接](images/08-symmetric.svg)

对称聚合的思路用一句话就能说清：

```text
revenue = SUM(DISTINCT 主键哈希 × 大数 + amount) − SUM(DISTINCT 主键哈希 × 大数)
```

同一个订单无论被复制成多少行，“哈希 + 值”都一模一样，`DISTINCT` 只留一份；再减去哈希部分，剩下的就是每个订单只算一次的和。本文作者在 DuckDB 中验证了这个思路：

```sql
select c.region,
  sum(distinct (hash(o.order_id)::hugeint * 1000000 + o.amount))
    - sum(distinct hash(o.order_id)::hugeint * 1000000) as revenue,
  sum(i.qty) qty
from orders o join customers c using(customer_id) join order_items i using(order_id)
group by 1;             -- [('EAST', 150, 4), ('WEST', 80, 4)]
```

上面是“思路演示”。Looker 实际生成的 SQL 会根据数据库方言使用不同的哈希函数和精度处理，可以在 Explore 的 “SQL” 标签里看到。

Ossie L3 用的是另一种同样正确的方法：**每个度量一个分支**。每个分支只沿“多 → 一”方向连到维度，分组聚合之后，再按维度 `FULL JOIN` 拼接起来（第 6.4 节有真实编译结果）。两种方法在这份数据上的结果完全一致：EAST 150 / 35 / 4，WEST 80 / NULL / 4。

### 5.5 Looker 的用法：不同角色的一天

**建模者（LookML 开发者）**

1. 打开开发模式（Development Mode），在个人分支上工作。
2. 在 LookML IDE 里新建或修改 view：先写 `sql_table_name`，再加 `dimension`、`dimension_group`、`measure`；**每个 view 都声明 `primary_key`**。
3. 在 model 里写 explore 和 join，**认真写 `relationship`**。
4. 点 “Validate LookML”，修正错误；在 Explore 里试查询，打开 SQL 标签核对生成的 SQL。
5. 写数据测试（LookML `test`：用一个 explore 查询加断言，例如“主键不重复”“某月收入等于财务数”）。
6. 提交、部署到生产；需要时跑 Content Validator，检查已有 Look 和仪表盘有没有被改坏。

**分析师 / 业务用户**

1. 选一个 explore，例如“客户分析”。
2. 在字段选择器里勾选维度和度量，加过滤条件。`always_filter` 的过滤会预先出现，只能改值不能删除。
3. 运行，切换可视化；可以加 pivot、总计、表计算（table calculations：对结果集做行间运算，例如占比、环比）。
4. 点击度量下钻（`drill_fields` 定义了下钻到哪些明细字段）。
5. 保存为 Look 或加到仪表盘；设置定时投递或告警。

**管理员**

- 配置数据库连接、角色与权限（model set、permission set）、用户属性（驱动 `access_filter` 行级安全）；
- 管理缓存与持久化派生表（PDT）的触发（datagroup）。

**应用与 AI**

- 通过 API / SDK 运行查询或嵌入仪表盘；
- 外部 BI 通过 Open SQL Interface 以 JDBC 查询 explore（见第 6.5 节）；
- Gemini 等对话式分析能力以 LookML 模型作为“落地”依据：字段的 `label`、`description` 决定了 AI 能否理解“销售额”指的是哪个度量。这与 Ossie 的 `ai_context` 设计动机完全相同。

### 5.6 LookML 的进阶能力（Ossie 没有直接对应的部分）

| 能力 | 作用 | Ossie 中的情况 |
|---|---|---|
| 派生表 / PDT | 用 SQL 或另一个 explore 的查询（native derived table）生成一张“表”，可持久化并按 datagroup 重建 | 可以用子查询作 `source`；持久化属于引擎职责 |
| extends / refinements | 复用、覆盖已有的 view 与 explore | 没有继承机制（本体层有 `extends`，但含义是概念继承） |
| Liquid 模板、parameter、templated filter | 根据用户输入改写 SQL | 没有：Ossie 表达式必须是静态、可移植的 SQL |
| 聚合感知（aggregate_table） | 自动把查询路由到预聚合表 | 属于引擎优化，不在交换格式里 |
| value_format、html、links、drill_fields | 展示与交互 | 不在核心规范里，只能进 `nonportable_extensions` |
| access_filter、access_grant、sql_always_where | 权限与强制过滤 | 核心规范没有；属于部署 / 治理范畴 |

这张表也说明了：**LookML 是“语义 + 展示 + 治理 + 性能”的混合体**。Ossie 只抽取其中“语义”这一部分来标准化，其余交给实现者，或者放进厂商扩展。

---

## 6. LookML ⇄ Ossie

### 6.1 对照表

![LookML 与 Ossie 对照](images/08-lookml-map.svg)

| Ossie | LookML | 说明 |
|---|---|---|
| semantic model | model（+ 若干 explore） | Ossie 一份文档对应一张全局关系图；LookML 一个 model 里有多个以不同 view 为起点的 explore |
| dataset | view | 都是“一张表的语义包装”；Ossie 的 `source` ≈ `sql_table_name` / 派生表 SQL |
| primary_key | `primary_key: yes` | 两边都表示粒度；复合键在 LookML 里要拼成一个隐藏维度 |
| field | dimension | 行级、标量；Ossie 用 `datatype` 和 `dimension.is_time` 区分类型与角色 |
| 时间字段 | dimension_group | LookML 自动展开时间粒度；Ossie 用 `DATE_TRUNC` 表达式在查询时表达 |
| metric | measure | 聚合；Ossie 区分数据集级与模型级，LookML 的 measure 都挂在某个 view 上 |
| relationship | explore 里的 join | Ossie 的关系是模型级的；LookML 的 join 属于某个 explore |
| cardinality | `relationship:` | 两边都用它判断是否会扇出 |
| L3 宽表查询 | Explore 查询 | 都是“选维度、度量、过滤，系统决定怎么连” |
| L2 `AGG(m)` | Open SQL Interface 的 `AGGREGATE()` | 都用一个特殊函数在 SQL 里求值预定义的度量（见第 6.5 节） |
| `ai_context` | `label` / `description` | Ossie 的更丰富：同义词、说明、示例 |
| `nonportable_extensions` | — | LookML 没有“厂商扩展区” |

### 6.2 实测：Ossie → LookML

`ossie-converters/bigquery`（1 889 行的 `ossie_to_lookml.py`）把 Ossie 转成 LookML。第 1 节的模型写成 Ossie 是这样（节选，完整文件通过了 `validate.py`）：

```yaml
version: 0.3.0.dev0
name: shop
ai_context:
  instructions: "收入只统计 orders.amount；退款单独看 refunds，不要从收入里扣。"
datasets:
  - name: orders
    source: shop.public.orders
    primary_key: [order_id]
    fields:
      - name: order_date
        datatype: Date
        dimension:
          is_time: true
        expression:
          sql: order_date
      - name: amount
        datatype: Integer
        expression:
          sql: amount
    metrics:
      - name: revenue
        description: 订单收入
        expression:
          sql: SUM(amount)
        ai_context:
          synonyms: ["销售额", "收入", "GMV"]
  # customers / order_items / returns 同理
relationships:
  - {name: orders_to_customers, from: orders, to: customers, from_columns: [customer_id], to_columns: [customer_id]}
  - {name: order_items_to_orders, from: order_items, to: orders, from_columns: [order_id], to_columns: [order_id]}
  - {name: returns_to_customers, from: returns, to: customers, from_columns: [customer_id], to_columns: [customer_id]}
metrics:
  - name: avg_order_value
    expression:
      sql: CAST(SUM(orders.amount) AS DOUBLE) / COUNT(DISTINCT orders.order_id)
```

运行 `uv run ossie-bigquery -i shop.ossie.yaml -o shop.lkml` 得到（节选）：

```lookml
view: orders {
  sql_table_name: `shop.public.orders` ;;
  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }
  dimension_group: order {                  # order_date → 组名 order（去掉 _date 后缀）
    type: time
    datatype: date
    timeframes: [raw, date, week, month, quarter, year]
    sql: ${TABLE}.order_date ;;
  }
  measure: revenue {
    type: sum
    sql: ${TABLE}.amount ;;
    description: "订单收入 (synonyms: 销售额, 收入, GMV)"   # ai_context 并入 description
  }
  measure: avg_order_value_sum_1 {          # 模型级比值指标被拆成隐藏的原生度量 …
    hidden: yes
    type: sum
    sql: ${orders.amount} ;;
  }
  measure: avg_order_value_count_distinct_2 {
    hidden: yes
    type: count_distinct
    sql: ${orders.order_id} ;;
  }
  measure: avg_order_value {                # … 再用 type: number 组合，保留对称聚合
    type: number
    sql: CAST(${avg_order_value_sum_1} AS FLOAT64) / ${avg_order_value_count_distinct_2} ;;
  }
}
explore: orders {
  join: customers {
    type: left_outer
    relationship: many_to_one
    sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
  }
}
explore: order_items {                      # 关系图按广度优先传递：order_items → orders → customers
  join: orders    { type: left_outer  relationship: many_to_one  sql_on: ${order_items.order_id} = ${orders.order_id} ;; }
  join: customers { type: left_outer  relationship: many_to_one  sql_on: ${orders.customer_id} = ${customers.customer_id} ;; }
}
explore: returns { ... }
```

`lkml` 解析结果：4 个 view、3 个 explore，语法正确。转换过程中，每个指标的 `datatype` 都被告警丢弃，因为 LookML measure 的类型由聚合方式决定，没有地方写它。

转换器的几个设计值得体会，它们都是在 Looker 的规则下“保住正确性”：

1. **比值指标不直接写成 `SUM(a)/COUNT(DISTINCT b)`。** 而是拆成隐藏的原生度量，再用 `type: number` 组合。Looker 只能对原生 `sum`、`count_distinct` 等度量做对称聚合；`type: number` 里手写的 `SUM()` 会被扇出放大。
2. **跨数据集的辅助度量放到它自己的 view 里。** 在 TPC-DS 的 `store_productivity` 中，`SUM(store.s_number_employees)` 成为 `store` view 的隐藏度量，于是每家店只算一次员工数，而不是每条销售记录算一次。
3. **`COUNT(x)` 写成 `type: sum` + `IF(x IS NOT NULL, 1, 0)`。** 同样是为了不被扇出放大。
4. **周的起点。** `DATE_TRUNC('week', d)` 转成 `DATE_TRUNC(d, WEEK(MONDAY))`，因为 Ossie 的周从周一开始，BigQuery 的 `WEEK` 从周日开始。这正是第 2 节的根因 ③。
5. **窗口函数无法作为 measure。** 在 TPC-DS 上，`cumulative_sales` 等指标被写成 `type: number` 并告警，需要手工改写。

TPC-DS 模型的转换结果，以复合主键为例：

```lookml
dimension: primary_key {
  primary_key: yes
  hidden: yes
  type: string
  sql: CONCAT(CAST(${TABLE}.ss_item_sk AS STRING), '|', CAST(${TABLE}.ss_ticket_number AS STRING)) ;;
}
```

### 6.3 回程：LookML → Ossie 会遇到什么

converter 的 README 把“LookML 导入”列为路线图的第一项（计划用 `lkml` 解析器实现 `lookml_to_ossie.py`）。可以预见的难点：

- **多个 explore vs 一张关系图。** 同一组 view 可能有多个 explore，各自的 join 方向、别名（`from:`）、可见字段（`fields:`）都不同。Ossie 只有一张全局关系图，需要决定如何合并，或者如何报告损失。
- **Liquid 与 parameter。** 带模板的 SQL 不是静态表达式，无法成为可移植的 Ossie 表达式。
- **治理信息。** `access_filter`、`sql_always_where`、`always_filter` 在 Ossie 核心规范里没有对应物。
- **展示信息。** `value_format`、`drill_fields`、`html` 只能进入扩展（README 提到将来可能用 `LOOKER` 或 `BIGQUERY` 厂商扩展承载）。
- **非原生度量。** `type: number` 里引用其他度量（`${revenue} / ${order_count}`），需要展开成 Ossie 的模型级表达式。

### 6.4 Explore 与 L3 宽表：一个关键差异

![Explore 与 L3](images/08-explore-vs-l3.svg)

两者都是“选维度和度量，系统决定怎么连”，但**连接图从哪里来**不同：

- **Looker** 的连接图由作者为每个 explore **手写**，以 base view 为根。“能把什么放在一起问”完全由 explore 决定。
- **Ossie L3** 使用模型里的**全局关系图**。引擎为每个度量找到它的“家”数据集，再从那里沿“多 → 一”方向走到所需的维度。

转换实测暴露了这个差异：shop 模型生成的三个 explore（`orders`、`order_items`、`returns`）中，**没有一个同时包含 orders 和 returns**。所以“按大区看收入和退款”在生成的 LookML 里问不出来，需要像第 5.3 节那样手写一个以 `customers` 为起点的 explore，并依赖对称聚合。

而在 Ossie L3 里，这个问题就是一个 JSON：

```json
{"dimensions": ["customers.region"], "metrics": ["orders.revenue", "returns.refunds", "order_items.units"]}
```

`uv run ossie-databricks compile-wide-table-query shop.ossie.yaml --query q.json -o q.sql` 生成了 142 行 SQL，核心是三个分支：

```sql
WITH b_orders AS (
  SELECT customers.region, 1 AS present, MEASURE(orders.revenue) AS revenue
  FROM shop__orders AS orders
  LEFT JOIN shop__customers AS customers ON orders.customer_id = customers.customer_id
  GROUP BY customers.region
), b_returns AS (
  SELECT customers.region, 1 AS present, MEASURE(returns.refunds) AS refunds
  FROM shop__returns AS returns
  LEFT JOIN shop__customers AS customers ON returns.customer_id = customers.customer_id
  GROUP BY customers.region
), b_order_items AS (
  SELECT customers.region, 1 AS present, MEASURE(order_items.units) AS units
  FROM shop__order_items AS order_items
  LEFT JOIN shop__orders AS orders ON order_items.order_id = orders.order_id
  LEFT JOIN shop__customers AS customers ON orders.customer_id = customers.customer_id
  GROUP BY customers.region
), e_orders AS (... WHERE FALSE), e_returns AS (...), e_order_items AS (...)
SELECT COALESCE(b_orders.region, b_returns.region, b_order_items.region) AS region,
       CASE WHEN b_orders.present IS NULL THEN e_orders.revenue ELSE b_orders.revenue END AS revenue,
       ...
FROM b_orders
FULL JOIN b_returns ON b_orders.region IS NOT DISTINCT FROM b_returns.region
FULL JOIN b_order_items ON COALESCE(b_orders.region, b_returns.region) IS NOT DISTINCT FROM b_order_items.region
CROSS JOIN e_orders CROSS JOIN e_returns CROSS JOIN e_order_items;
```

用同样的结构在 DuckDB 上执行，结果是 `[('EAST', 150, 35, 4), ('WEST', 80, None, 4)]`，与对称聚合一致。

两种设计各有取舍：

- **Looker 的 explore 更灵活。** 允许一对多方向的维度（对称聚合兜底），也允许作者为同一组表设计多个“视角”。
- **Ossie L3 更“自动”且更保守。** 本版只支持“多 → 一”路径，歧义一律报错（`E_UNSUPPORTED_FILTER_PATH` 等）。规范附录 A 把一对多路径、显式选择关系与角色等列为未来扩展。

### 6.5 Looker 的 `AGGREGATE()` 与 Ossie 的 `AGG()`

Looker 的 Open SQL Interface 允许外部工具用 SQL 查询 explore。按 Looker 官方文档的描述：LookML model 呈现为 schema，explore 呈现为表，**度量必须用 `AGGREGATE()` 函数来取值**，例如：

```sql
SELECT `customers.region`, AGGREGATE(`orders.revenue`)
FROM `shop`.`customers`
GROUP BY 1
```

（以上语法依据 Looker 文档的公开描述，写作环境未能联网核对最新版本。）

这与 Ossie L2 的设计惊人地相似：

```sql
SELECT c.region, AGG(o.revenue)
FROM orders o LEFT JOIN customers c ON o.customer_id = c.customer_id
GROUP BY c.region
```

两者解决的是同一个问题：**SQL 里没有“预定义的度量”这个概念**，普通的 `SUM` 不知道自己会不会被 join 放大。所以要用一个特殊函数告诉引擎“请按模型里定义的方式、按它自己的粒度求值”。

区别在于，Ossie 把它写成了公开规范（`relational_semantics.md`，以论文 *Measures in SQL* 为基础），并给出了 G1、G2 两条可测试的保证；Looker 的 `AGGREGATE()` 是 Looker 产品的接口。

---

## 7. 概念辨析：本体、维度、度量、Explore……它们是什么关系

### 7.1 三层：本体 · 语义模型 · 物理模型

![三层概念](images/08-concept-layers.svg)

| 层 | 回答的问题 | 典型概念 | 变化频率 |
|---|---|---|---|
| 本体（L4） | 业务世界里**有什么**，它们之间**是什么关系** | 概念（实体、值类型）、关系与角色、标识、派生、约束 | 最慢：业务不变，本体就不变 |
| 语义模型（L1） | 从表里**怎么算**出业务数字 | 数据集、字段 / 维度、度量 / 指标、关系与基数、ai_context | 中等：口径、表结构变化时调整 |
| 物理模型 | 数据**存在哪**、长什么样 | 表、列、外键、SQL 方言 | 最快：迁移、重构、换数仓 |

层与层之间靠映射相连：

- 本体通过**映射文档**落到语义模型（第 06 篇第 7 节）；
- 语义模型通过 `source` 和 `expression` 落到物理表。

好处是：换了数仓只改下层；改了口径只改中层；业务含义稳定在上层。

### 7.2 每个概念回答一个问题

![每个概念回答一个问题](images/08-concept-questions.svg)

把一句业务问题“**EAST 大区上个月的销售额**”拆开：

- **本体概念**给出“名词”：客户、订单、大区；
- **维度**给出“按……”：按大区、按月；
- **度量**给出“多少”：销售额 = `SUM(orders.amount)`；
- **过滤**给出“只看哪些”：`region = 'EAST'`，上个月；
- **关系与基数**决定“能不能放在一起算”：订单多对一客户，所以按客户的大区汇总订单不会算重；
- **Explore / 宽表**给出“在哪个语境里问”：从订单出发，还是从客户出发；
- **ai_context / 本体读法**给出“这个词是什么意思”：“销售额”就是 revenue，不扣退款。

### 7.3 维度与度量：粒度和可加性

**维度（dimension）**是行级的值，用来分组和过滤。**度量（measure）**是把一组行聚合成一个值的规则。两者的分界线是**粒度**：维度的值属于“某一行”，度量的值属于“某一组行”。

这条分界线带来几条必须遵守的规则，Ossie 都写进了规范：

- **字段（维度）里不能有聚合。** `validate.py` 会报 `[Scope] … A field expression is scalar, with no aggregations`（第 04 篇）。
- **度量的可加性不同：**
  - `SUM`、`COUNT` 是**可加**的：分大区的和可以再加成总和；
  - `COUNT DISTINCT` **不可加**：两个大区的去重客户数相加，可能重复计算跨区客户；
  - 比值**不可加**：比值的平均不等于平均的比值；
  - 余额、库存一类是**半可加**的：可以跨地区相加，不能跨时间相加。

  这就是为什么度量必须保存“公式”，而不是“结果”。
- **时间是特殊的维度。** 它有层级（日 → 周 → 月），有方言差异（周起点、时区）。LookML 用 `dimension_group` 一次展开所有粒度；Ossie 用 `datatype`（Date / DateTime / DateTimeTz）加 `dimension.is_time` 标记角色，在查询时用 `DATE_TRUNC` 表达粒度。

### 7.4 measure 与 metric：不同工具的用词

“度量”这个词在不同工具里含义略有不同，这是转换器最容易出错的地方之一：

| 工具 | 用词 | 含义 |
|---|---|---|
| LookML | measure | 挂在某个 view 上的聚合；`type: number` 可以组合其他 measure |
| dbt MetricFlow | measure → metric | measure 是语义模型里的聚合构件；metric 是对外的指标（simple / ratio / cumulative / derived / conversion） |
| Cube | measure | 挂在 cube 上的聚合 |
| Power BI | measure | 一段 DAX，在筛选上下文中求值 |
| Snowflake 语义视图 | fact / metric | fact 是行级数值，metric 是聚合 |
| Ossie L1 | metric | 数据集级（只引用本数据集）或模型级（可跨数据集） |
| Ossie L2 | measure（列类型） | 一种“带聚合语义的列”，只能用 `AGG()` 求值 |

### 7.5 关系与基数：为什么基数决定聚合是否安全

关系不只是“怎么连”的 `ON` 条件，**基数（cardinality）**才是它的语义核心：

- **多对一（订单 → 客户）：** 从订单出发连到客户，订单行数不变。客户的属性（大区）可以安全地作为订单度量的维度。
- **一对多（客户 → 订单）：** 从客户出发连到订单，客户行被复制。这时客户上的度量（例如客户数）会被放大，这就是扇出。
- **两个一对多（客户 → 订单，客户 → 退货）：** 订单与退货形成笛卡尔积，两边都被放大，这就是鸿沟陷阱。

三种工具的对策不同，但都依赖“声明的基数”和“声明的主键”：

- **Looker：** 根据 `relationship` 与 `primary_key` 启用对称聚合；
- **Ossie L2：** 规定度量按自己的源行求值（行身份，第 02 篇）；
- **Ossie L3：** 只走“多 → 一”路径，再拼接分支。

**基数或主键写错，就会静默算错。**

### 7.6 Explore、模型边界与宽表：查询的“视角”

- **Looker 的 explore** 是作者设计好的“视角”：从哪张表出发、能连到哪些表、能看到哪些字段、带哪些强制过滤。它同时是**语义单位**和**产品界面**，业务用户看到的“数据集”就是 explore。
- **Ossie 的语义模型**是一个“边界”：一份文档里的数据集与关系构成一张图。
  - L3 把这张图“摊平”成一张逻辑宽表，任意维度和度量都可以组合，只要引擎能找到无歧义的路径；
  - L2 把每个数据集暴露为关系，由用户自己写 join。
- **对 AI 来说，这个差别很重要。** explore 是人为“限定”的视角，能避免 AI 乱连表；宽表是“声明式”的，AI 只需要说出维度和度量，连接由规范保证正确。Ossie 规范明确说，L3 面向 “ad-hoc users, AI agents, and BI tools without their own data model”。

### 7.7 本体：语义模型之上的“业务事实”层

语义模型说的是“表怎么算”，本体说的是“世界是什么样”。同一个例子写成本体（本文作者编写，已通过 `validate.py --schema ontology/ontology.json`，并被 `ontology/` 包解析为 AST）：

```yaml
version: 0.3.0.dev0
name: shop_ontology
ontology:
- concept: Money
  type: ValueType
  extends: [Integer]
  requires: [Money >= 0]                      # 约束：金额非负
- concept: Customer
  type: EntityType
  identify_by: [id]
  relationships:
  - name: id
    roles: [{concept: CustomerId}]
    verbalizes: ['{Customer} is identified by {CustomerId}']
    multiplicity: OneToOne
  - name: livesIn
    roles: [{concept: Region}]
    verbalizes: ['{Customer} lives in {Region}']
    multiplicity: ManyToOne
- concept: Order
  type: EntityType
  identify_by: [id]
  relationships:
  - name: placedBy
    roles: [{concept: Customer}]
    verbalizes: ['{Order} is placed by {Customer}', '{Customer} places {Order}']   # 同一事实的两种读法
    multiplicity: ManyToOne
  - name: amount
    roles: [{concept: Money}]
    verbalizes: ['{Order} totals {Money}']
    multiplicity: ManyToOne
- concept: BigOrder                           # 派生概念：金额大于 100 的订单
  type: EntityType
  extends: [Order]
  derived_by: [Order.amount > 100]
# CustomerId / OrderId / RegionName / Region 的定义略
```

本体与语义模型的对应和区别：

| 本体 | 语义模型 | 区别 |
|---|---|---|
| 概念 `Order`（EntityType） | 数据集 `orders` | 概念是“业务里的东西”；数据集是“一张表”。一个概念可以来自多张表，一张宽表也可能混了多个概念 |
| `identify_by: [id]` | `primary_key: [order_id]` | 标识可以是对其他实体的引用，例如“明细由（订单，行号）标识”（第 14 篇的 NVIDIA 例子） |
| 关系 `placedBy` + 读法 | relationship `orders_to_customers` | 本体关系可以是 n 元的、带角色名和自然语言读法；语义模型关系只是等值连接加基数 |
| 值类型 `Money`、`requires` | 字段的 `datatype` | 本体能表达“金额”是一种有约束的值，而不只是 Integer |
| `derived_by` | 指标或过滤 | 派生概念和派生关系像“视图”，可以被推理引擎编译成规则（第 14 篇的 RelationalAI） |
| 读法 `verbalizes` | `ai_context.synonyms` | 读法给出可生成自然语言的模板；同义词只是词表 |

为什么要单独一层？因为 ⑤“名字与含义”这类问题，用 SQL 和语义模型都说不清楚。当 AI 助手回答“哪些客户下过大单”时，它需要知道：

- “客户”“下单”“大单”分别对应哪个概念、哪个关系、哪条派生规则；
- 再经映射文档落到 `orders.amount > 100`。

### 7.8 跨工具术语对照

![术语对照](images/08-term-matrix.svg)

这张表是“粗略对应”，不是一一等价。表里每一处“对不齐”，正是 ossie-converters 中某个转换器要处理或报告损失的地方。

### 7.9 一个问题走完四层

![走完四层](images/08-walkthrough.svg)

把本文所有产物串起来，回答“按大区看收入和退款”：

1. **本体**写下“客户住在大区、客户下订单、订单有金额”（`shop.ontology.yaml`，校验通过）。
2. **语义模型**写下 `orders.revenue = SUM(amount)`、`returns.refunds = SUM(refund)` 和三条多对一关系（`shop.ossie.yaml`，校验通过）。
3. **宽表查询**只说维度和度量（`q.json`）。
4. **编译**：`ossie-databricks` 生成三个分支加三个空输入 CTE，共 142 行 SQL（`q.sql`）。
5. **结果**：EAST 150 / 35 / 4，WEST 80 / NULL / 4，与 Looker 对称聚合的思路得到的结果一致。

同样的模型交给 `ossie-bigquery`，就得到可以放进 Looker 项目的 LookML。只是“同时问两个事实表”需要在 Looker 里补一个以客户为起点的 explore。

---

## 8. 小结：Ossie 对 Looker 用户、对整个生态意味着什么

1. **Ossie 与 Looker 的目标相同：** 口径写一次、算法不出错、用户只选字段。LookML 证明了这条路是对的，Ossie 要把它从一个产品里**抽出来**，变成：
   - 可交换的文件：L1 + 33 个转换器；
   - 可测试的语义：L2 / L3 + 合规夹具；
   - 可共享的含义：`ai_context` + L4 本体。
2. **Ossie 不替代 LookML。** Looker 仍然是很好的“实现者”：
   - Ossie → LookML 已经可用（`ossie-bigquery`）；
   - LookML → Ossie 在路线图中；
   - Looker 独有的展示、治理与性能特性，可以留在 Looker 里，或者放进厂商扩展。
3. **对多工具并存的公司：** 一份 Ossie 模型可以同时生成 LookML、dbt 语义清单、Cube 模型、Power BI 模型……，interop 框架（第 11 篇）会告诉你每次转换丢了什么。
4. **对 AI：** AI 助手最常犯的错误，正是第 1 节里的扇出、鸿沟和口径漂移。Ossie 给 AI 提供三样东西：
   - 一个**不会算错的查询接口**：L3 只需说维度和度量；
   - 一份**写明含义的定义**：`ai_context`；
   - 一张**业务概念图**：本体。

   这也是 README 把 “AI Hallucinations” 列为要解决的问题之一的原因。

---

## 9. 练习

1. 在 DuckDB 里重现第 1 节的四个数字，然后给 `customers` 加一个“客户数”度量，观察它在 `customers ⋈ orders` 之后被放大成多少。
2. 把第 5.3 节的 `explore: customers` 中 `orders` 的 `relationship` 错写成 `many_to_one`。根据 Looker 文档描述的对称聚合规则，推断 `orders.revenue` 还会不会被正确去重，并说明原因。
3. 用 `ossie-bigquery` 转换 `ossie/examples/tpcds_semantic_model.yaml`，找到 `store_productivity` 的两个隐藏辅助度量，解释为什么 `store_productivity_sum_2` 放在 `store` view 里。
4. 把 shop 模型的 L3 查询改成 `{"dimensions": ["orders.order_id"], "metrics": ["returns.refunds"]}`。从 returns 到 orders 要先“多→一”到 customers，再“一→多”到 orders。先按第 02 篇和 `wide_table_semantics.md` 的规则预测结果，再运行 `ossie-databricks compile-wide-table-query` 验证。本文作者实测得到 `E_NO_PATH: metric returns.refunds does not reach orders, the dataset of dimension orders.order_id, and nor does any other metric`，退出码 1。
5. 为 shop 本体写一条派生关系“客户是大客户：至少有一个大单”，并思考它在语义模型里应该如何表达（提示：过滤 + `COUNT DISTINCT`，还是一个新的数据集？）。
